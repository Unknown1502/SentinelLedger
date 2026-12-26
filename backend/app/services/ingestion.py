"""Validate, normalise, deduplicate and open cases (FR-001..FR-005)."""
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.db.models import Alert, Case
from app.ledger import hash_chain as hc
from app.ledger import service as ledger
from app.security.injection import detect_injection
from app.security.limits import bounded
from app.services.adapters import NormalizedAlert, adapt
from app.services.ioc import extract_indicators

MERGE_WINDOW = timedelta(minutes=10)
MERGEABLE = ("QUEUED", "INVESTIGATING", "AWAITING_APPROVAL")


class IdempotencyConflict(ValueError):
    pass


def fingerprint(alert: NormalizedAlert, raw: dict, origin: str, run_id) -> str:
    """Only alerts identical apart from delivery id and timestamp may merge (T-04).

    The raw payload is compared too: the normalised form cuts long titles, hosts and users.
    """
    content = alert.model_dump(mode="json", exclude={"event_id", "timestamp"})
    sent = {k: v for k, v in raw.items() if k not in ("timestamp", "id", "event_id")}
    return hc.digest({"origin": origin, "run": str(run_id or ""), "alert": content, "raw": sent})


async def ingest(db, source: str, payload: dict, *, idempotency_key: str | None = None,
                 origin: str = "live", run_id: uuid.UUID | None = None) -> dict:
    raw = bounded(payload)
    alert = adapt(source, raw)
    raw_digest = hc.digest(raw)
    key = f"{origin}:{run_id or ''}:{source}:{idempotency_key or raw_digest}"
    for attempt in range(3):
        try:
            return await _store(db, raw, raw_digest, alert, key, origin, run_id)
        except IntegrityError:  # a concurrent delivery won the unique index; read its result
            if attempt == 2:
                raise
    raise AssertionError("unreachable")


def _result(case: Case, alert_id, *, duplicate=False, merged=False) -> dict:
    return {"case_id": str(case.id), "alert_id": str(alert_id), "status": case.status,
            "duplicate": duplicate, "merged": merged}


async def _store(db, raw, raw_digest, alert, key, origin, run_id) -> dict:
    async with db() as session, session.begin():
        existing = await session.scalar(select(Alert).where(Alert.idempotency_key == key))
        if existing is not None:
            if hc.digest(existing.raw_payload) != raw_digest:
                raise IdempotencyConflict("Idempotency-Key was already used for a different alert")
            return _result(await session.get(Case, existing.case_id), existing.id, duplicate=True)

        indicators = extract_indicators({"title": alert.title, "fields": alert.fields})
        injection = detect_injection(raw)
        print_ = fingerprint(alert, raw, origin, run_id)
        case = await session.scalar(
            select(Case).where(Case.fingerprint == print_, Case.status.in_(MERGEABLE),
                               Case.created_at > datetime.now(timezone.utc) - MERGE_WINDOW)
            .order_by(Case.created_at.desc()).limit(1).with_for_update())
        merged = case is not None
        if case is None:
            case = Case(
                id=uuid.uuid4(), title=alert.title, status="QUEUED", severity=alert.severity, family=alert.family,
                source=alert.source, host=alert.host, user_name=alert.user, rule_id=alert.rule_id,
                event_time=alert.timestamp, fingerprint=print_, indicators=indicators,
                injection_detected=injection["detected"], origin=origin, benchmark_run_id=run_id, investigation={})
            session.add(case)
            await session.flush()
            ledger.init_head(session, case.id)
            await session.flush()

        row = Alert(id=uuid.uuid4(), case_id=case.id, source=alert.source, idempotency_key=key, raw_payload=raw,
                    normalized=alert.model_dump(mode="json"), merged=merged)
        session.add(row)
        await session.flush()
        await ledger.append(
            session, case.id, agent_name="ingestion", action_type="alert.merged" if merged else "alert.received",
            input_data=raw,
            output={"alert_id": row.id, "source": alert.source, "title": alert.title, "severity": alert.severity,
                    "family": alert.family, "indicators": indicators, "injection": injection,
                    "raw_digest": raw_digest})
        return _result(case, row.id, merged=merged)
