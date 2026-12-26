"""Stage 1, deterministic: build the CaseBundle (FR-006). No model."""
import json
from datetime import datetime, timedelta, timezone

from sqlalchemy import or_, select

from app.db.models import Alert, Case
from app.ledger.hash_chain import format_ts
from app.security.injection import detect_injection
from app.security.redaction import redact

MAX_INDICATORS = 25
MAX_ALERT_CHARS = 20_000


async def first_alert(session, case_id) -> Alert:
    return await session.scalar(
        select(Alert).where(Alert.case_id == case_id, Alert.merged.is_(False)).limit(1))


def alert_view(alert: Alert) -> dict:
    """The redacted alert as a model sees it. Oversized field sets are cut and flagged."""
    n = alert.normalized
    view = redact({k: n.get(k) for k in ("source", "title", "severity", "family", "host", "user", "rule_id",
                                         "timestamp", "fields")})
    fields = json.dumps(view["fields"], sort_keys=True, ensure_ascii=False)
    if len(fields) > MAX_ALERT_CHARS:
        view["fields"] = fields[:MAX_ALERT_CHARS]
        view["truncated"] = True
    return view


async def _related(session, case: Case) -> list[str]:
    """Other cases in the last day sharing a host, user or external indicator."""
    matches = []
    if case.host:
        matches.append(Case.host == case.host)
    if case.user_name:
        matches.append(Case.user_name == case.user_name)
    matches += [Case.indicators.contains([i]) for i in case.indicators[:10] if i["scope"] == "external"]
    if not matches:
        return []
    run = Case.benchmark_run_id.is_(None) if case.benchmark_run_id is None else (
        Case.benchmark_run_id == case.benchmark_run_id)
    ids = await session.scalars(
        select(Case.id).where(Case.id != case.id, Case.origin == case.origin, run,
                              Case.created_at > datetime.now(timezone.utc) - timedelta(hours=24), or_(*matches))
        .order_by(Case.created_at.desc()).limit(20))
    return [str(i) for i in ids]


async def build_bundle(session, case: Case) -> dict:
    alert = await first_alert(session, case.id)
    gaps = [name for name, value in (("host", case.host), ("rule_id", case.rule_id)) if not value]
    if len(case.indicators) > MAX_INDICATORS:
        gaps.append("indicators_truncated")
    if alert_view(alert).get("truncated"):
        gaps.append("alert_truncated")
    return {
        "case_id": str(case.id), "title": case.title, "family": case.family, "severity": case.severity,
        "host": case.host, "user": case.user_name, "rule_id": case.rule_id,
        "event_time": format_ts(case.event_time), "indicators": case.indicators[:MAX_INDICATORS],
        "related_case_ids": await _related(session, case), "injection": detect_injection(alert.raw_payload),
        "telemetry_gaps": gaps,
    }
