"""Quota and provider health from broker state. Looking at health never spends quota."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select

from app.broker.quota_broker import Limit, QuotaBroker
from app.db.models import ApiQuotaState, ProviderRequestLog
from app.ledger.hash_chain import format_ts


def _future(value, now):
    return format_ts(value) if value and value > now else None


async def quota(broker: QuotaBroker) -> dict:
    now = datetime.now(timezone.utc)
    out = []
    async with broker.db() as s:
        for name in sorted({p.quota_key for p in broker.providers.values()}):
            key = f"sim:{name}" if broker.namespace == "sim" else name
            state = await s.get(ApiQuotaState, key)
            limit = broker.limits.get(name, Limit())
            windows = []
            for allowed, seconds in limit.windows:
                used = await s.scalar(select(func.count()).select_from(ProviderRequestLog).where(
                    ProviderRequestLog.provider == key,
                    ProviderRequestLog.reserved_at > now - timedelta(seconds=seconds)))
                windows.append({"limit": allowed, "seconds": seconds, "used": used})
            out.append({
                "provider": name, "windows": windows, "per_day": limit.per_day,
                "day_used": state.day_count if state and state.day == now.date() else 0,
                "blocked_until": _future(state.blocked_until, now) if state else None,
                "circuit_open_until": _future(state.circuit_open_until, now) if state else None,
                "consecutive_failures": state.consecutive_failures if state else 0,
                "last_outcome": state.last_outcome if state else None,
            })
    return {"mode": broker.namespace, "providers": out}


async def providers(broker: QuotaBroker, investigator, skeptic) -> dict:
    health = {p["provider"]: p for p in (await quota(broker))["providers"]}
    async with broker.db() as s:
        rows = {name: await s.get(ApiQuotaState, broker.outcome_key(p)) for name, p in broker.providers.items()}
    own = {name: row.last_outcome if row else None for name, row in rows.items()}
    out = []
    for name, provider in sorted(broker.providers.items()):
        state = health[provider.quota_key]  # blocks and open circuits are shared with the quota
        if not provider.configured:
            status = "unconfigured"
        elif state["circuit_open_until"]:
            status = "circuit_open"
        elif state["blocked_until"]:
            status = "rate_limited"
        elif own[name] is None:
            status = "unverified"  # configured but never called
        else:
            status = "ok" if own[name] == "ok" else "failing"
        out.append({"name": name, "status": status, "configured": provider.configured,
                    "simulated": provider.simulated, "types": list(provider.types),
                    "last_outcome": own[name]})
    names = [getattr(m, "name", None) for m in (investigator, skeptic)]
    return {"mode": broker.namespace, "providers": out, "models": {
        "investigator": names[0], "skeptic": names[1],
        "simulated": any(n and n.startswith("simulator:") for n in names)}}
