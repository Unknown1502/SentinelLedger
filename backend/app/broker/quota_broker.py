"""The only path to threat-intel providers: cache, quota, retry, breaker (docs/09, ADR-004)."""
import asyncio
import logging
import random
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from app.broker.providers.base import Provider, ProviderError, ProviderResult
from app.db.models import ApiQuotaState, IocCache, ProviderRequestLog
from app.ledger.hash_chain import digest, format_ts

log = logging.getLogger("sentinel.broker")

TIMEOUT_SECONDS = 8.0
MAX_ATTEMPTS = 3
BREAKER_FAILURES = 5


@dataclass(frozen=True)
class Limit:
    windows: tuple[tuple[int, int], ...] = ()  # (requests, seconds), rolling
    per_day: int | None = None


class Denied(Exception):
    pass


def ttl_for(provider: str, ioc_type: str, verdict: str) -> timedelta:
    if provider.endswith("kev"):
        return timedelta(hours=1)
    if ioc_type == "cve":
        return timedelta(days=7)
    return timedelta(hours=24) if verdict in ("clean", "not_listed") else timedelta(hours=1)


def evidence_id(provider: str, value: str, response_digest: str) -> str:
    return "ev-" + digest([provider, value, response_digest])[:16]


class QuotaBroker:
    def __init__(self, db, providers: dict[str, Provider], limits: dict[str, Limit], *, namespace: str,
                 sleep=asyncio.sleep, timeout: float = TIMEOUT_SECONDS):
        self.db, self.providers, self.limits, self.namespace = db, providers, limits, namespace
        self.sleep, self.timeout = sleep, timeout

    def quota_key(self, provider: Provider) -> str:
        # Simulated traffic must never consume or report real quota.
        return f"sim:{provider.quota_key}" if self.namespace == "sim" else provider.quota_key

    async def lookup(self, name: str, ioc_type: str, value: str, case_id: uuid.UUID | None = None) -> dict:
        provider = self.providers[name]
        cached = await self._cached(provider, ioc_type, value)
        if cached and cached[1] > datetime.now(timezone.utc):
            return {**cached[0], "from_cache": True}
        if not provider.configured:
            return self._degraded(provider, ioc_type, value, "not_configured", cached)

        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                log_id = await self._reserve(provider, ioc_type, case_id)
            except Denied as denied:
                return self._degraded(provider, ioc_type, value, str(denied), cached)
            started = time.monotonic()
            try:
                async with asyncio.timeout(self.timeout):
                    result = await provider.fetch(ioc_type, value)
            except TimeoutError:
                error = ProviderError("timeout")
            except ProviderError as exc:
                error = exc
            else:
                await self._finish(provider, log_id, "ok", 200, started)
                return await self._store(provider, ioc_type, value, result)

            retrying = error.kind in ("timeout", "server") and attempt < MAX_ATTEMPTS
            await self._finish(provider, log_id, error.kind, error.status, started, error=error, final=not retrying)
            log.warning("provider_error", extra={"provider": name, "kind": error.kind, "attempt": attempt,
                                                 "provider_request_id": str(log_id)})
            if not retrying:
                return self._degraded(provider, ioc_type, value, error.kind, cached)
            await self.sleep(min(4.0, 0.5 * 2 ** (attempt - 1) + random.random() / 4))
        raise AssertionError("unreachable")

    def outcome_key(self, provider: Provider) -> str:
        """Where this provider's own last outcome is kept; the quota row when the quota is not shared."""
        key = self.quota_key(provider)
        return key if provider.name == provider.quota_key else f"{key}/{provider.name}"

    async def _reserve(self, provider: Provider, ioc_type: str, case_id) -> uuid.UUID:
        key = self.quota_key(provider)
        limit = self.limits.get(provider.quota_key, Limit())
        async with self.db() as s, s.begin():
            await s.execute(insert(ApiQuotaState).values(provider=key, day=func.current_date(), day_count=0,
                                                         consecutive_failures=0).on_conflict_do_nothing())
            state = await s.scalar(select(ApiQuotaState).where(ApiQuotaState.provider == key).with_for_update())
            now = await s.scalar(select(func.clock_timestamp()))  # read after the lock is held
            if state.day != now.astimezone(timezone.utc).date():
                state.day, state.day_count = now.astimezone(timezone.utc).date(), 0
            if state.circuit_open_until and state.circuit_open_until > now:
                raise Denied("circuit_open")
            if state.blocked_until and state.blocked_until > now:
                raise Denied("blocked_by_retry_after")
            if limit.per_day is not None and state.day_count >= limit.per_day:
                raise Denied("daily_limit")
            for allowed, seconds in limit.windows:
                used = await s.scalar(select(func.count()).select_from(ProviderRequestLog).where(
                    ProviderRequestLog.provider == key,
                    ProviderRequestLog.reserved_at > now - timedelta(seconds=seconds)))
                if used >= allowed:
                    raise Denied("window_limit")
            state.day_count += 1
            entry = ProviderRequestLog(id=uuid.uuid4(), provider=key, ioc_type=ioc_type, reserved_at=now,
                                       case_id=case_id)
            s.add(entry)
            return entry.id

    async def _finish(self, provider, log_id, outcome, status, started, *, error=None, final=True) -> None:
        async with self.db() as s, s.begin():
            state = await s.scalar(select(ApiQuotaState).where(
                ApiQuotaState.provider == self.quota_key(provider)).with_for_update())
            entry = await s.get(ProviderRequestLog, log_id)
            entry.outcome, entry.http_status = outcome, status
            entry.latency_ms = int((time.monotonic() - started) * 1000)
            state.last_outcome = outcome
            if provider.name != provider.quota_key:  # shared quota: record who was actually called
                await s.execute(insert(ApiQuotaState).values(
                    provider=self.outcome_key(provider), day=func.current_date(), day_count=0,
                    consecutive_failures=0, last_outcome=outcome,
                ).on_conflict_do_update(index_elements=["provider"], set_={"last_outcome": outcome}))
            now = datetime.now(timezone.utc)
            if error is None:
                state.consecutive_failures, state.circuit_open_until = 0, None
            elif error.kind == "rate_limited":
                wait = min(error.retry_after if error.retry_after is not None else 60.0, 86_400)
                state.blocked_until = now + timedelta(seconds=wait)
            elif error.kind == "auth":
                state.circuit_open_until = now + timedelta(minutes=15)
            elif final:
                state.consecutive_failures += 1
                if state.consecutive_failures >= BREAKER_FAILURES:
                    state.circuit_open_until = now + timedelta(seconds=60)

    async def _cached(self, provider, ioc_type, value) -> tuple[dict, datetime] | None:
        async with self.db() as s:
            row = await s.scalar(select(IocCache).where(
                IocCache.namespace == self.namespace, IocCache.provider == provider.name,
                IocCache.ioc_type == ioc_type, IocCache.ioc_hash == digest(value)))
            return (row.record, row.expires_at) if row else None

    async def _store(self, provider, ioc_type, value, result: ProviderResult) -> dict:
        now = datetime.now(timezone.utc)
        expires = now + ttl_for(provider.name, ioc_type, result.verdict)
        record = {
            "evidence_id": evidence_id(provider.name, value, result.digest), "provider": provider.name,
            "indicator": value, "indicator_type": ioc_type, "verdict": result.verdict,
            "observation": result.observation, "confidence": result.confidence,
            "source_timestamp": result.source_timestamp, "retrieved_at": format_ts(now),
            "expires_at": format_ts(expires), "response_digest": result.digest, "degraded": False,
            "degraded_reason": None, "from_cache": False, "simulated": provider.simulated,
        }
        values = dict(namespace=self.namespace, provider=provider.name, ioc_type=ioc_type, ioc_value=value,
                      ioc_hash=digest(value), record=record, response_digest=result.digest, fetched_at=now,
                      expires_at=expires)
        async with self.db() as s, s.begin():
            await s.execute(insert(IocCache).values(id=uuid.uuid4(), **values).on_conflict_do_update(
                index_elements=["namespace", "provider", "ioc_type", "ioc_hash"],
                set_={k: values[k] for k in ("record", "response_digest", "fetched_at", "expires_at")}))
        return record

    def _degraded(self, provider, ioc_type, value, reason, cached) -> dict:
        if cached:  # stale evidence is shown, but marked so it cannot support closure
            return {**cached[0], "from_cache": True, "degraded": True, "degraded_reason": f"stale:{reason}"}
        now = format_ts(datetime.now(timezone.utc))
        response_digest = digest([provider.name, value, "degraded", reason])
        return {
            "evidence_id": evidence_id(provider.name, value, response_digest), "provider": provider.name,
            "indicator": value, "indicator_type": ioc_type, "verdict": "unknown",
            "observation": f"no evidence: {reason}", "confidence": None, "source_timestamp": None,
            "retrieved_at": now, "expires_at": now, "response_digest": response_digest, "degraded": True,
            "degraded_reason": reason, "from_cache": False, "simulated": provider.simulated,
        }
