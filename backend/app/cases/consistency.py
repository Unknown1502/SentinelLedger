"""Do the records the dashboard shows still match what the ledger says happened?

The case page reads ordinary tables, which the application role may update. The ledger is append-only, so
it is the reference. Callers must hold the chain head lock (ledger.verify does) so that no append lands
between the reads.
"""
from sqlalchemy import select

from app.db.models import Alert, ApprovalRequest, Case
from app.ledger import hash_chain as hc
from app.ledger import service as ledger
from app.services.adapters import adapt

RECEIVED = ("alert.received", "alert.merged")


def _statuses(entries: list[dict]) -> set[str]:
    """The case statuses the ledger allows right now."""
    allowed = {"QUEUED", "INVESTIGATING"}
    for entry in entries:
        action, out = entry["action_type"], entry["output_json"]
        if action == "policy.decided":
            allowed = {"CLOSED_BENIGN" if out["auto_close"] else "AWAITING_APPROVAL"}
        elif action.startswith("approval.") or action == "investigation.failed":
            allowed = {out["status"]} | ({"INVESTIGATING"} if out["status"] == "QUEUED" else set())
        elif action == "investigation.abandoned":
            allowed = {"FAILED"}
    return allowed


def _investigation(outputs: dict) -> tuple[dict, str | None, int | None, bool]:
    """What the case should hold: the investigation record, verdict, risk score and degraded mark."""
    decided = outputs.get("policy.decided")
    if decided is None:
        return {}, None, None, False
    pack, first, review = (outputs["enrichment.completed"], outputs["investigation.completed"],
                           outputs["skeptic.completed"])
    record = {
        "bundle": outputs["triage.completed"], "evidence": pack["records"],
        "degraded_sources": pack["degraded_sources"], "investigator": first, "skeptic": review,
        "policy": decided, "containment": decided["containment"],
    }
    degraded = pack["critical_degraded"] or not (first["valid"] and review["valid"])
    return record, first["verdict"], review["adjusted_risk_score"] if review["valid"] else None, degraded


def _alert_checks(case: Case, alerts: list[Alert], received: list[dict]) -> list[str]:
    recorded = {e["output_json"]["alert_id"]: e for e in received}
    if set(recorded) != {str(a.id) for a in alerts}:
        return ["received alerts"]
    found = []
    if any(hc.digest(a.raw_payload) != recorded[str(a.id)]["input_digest"] for a in alerts):
        found.append("original alert")
    first = received[0]["output_json"]
    opening = next(a for a in alerts if str(a.id) == first["alert_id"])
    sent = adapt(opening.source, opening.raw_payload)
    shown = (case.title, case.severity, case.family, case.source, case.host, case.user_name, case.rule_id,
             case.injection_detected)
    expected = (first["title"], first["severity"], first["family"], first["source"], sent.host, sent.user,
                sent.rule_id, first["injection"]["detected"])
    if hc.normalize(list(shown)) != hc.normalize(list(expected)) or case.event_time != sent.timestamp:
        found.append("case summary")
    if hc.normalize(case.indicators) != first["indicators"]:
        found.append("indicators")
    return found


async def check(session, case_id) -> dict:
    """Verify the chain, then compare the stored records with it."""
    verification = await ledger.verify(session, case_id)  # takes the chain head lock
    case = await session.get(Case, case_id, populate_existing=True)
    found = [] if verification["valid"] else ["ledger chain"]
    found += await mismatches(session, case, await ledger.load_entries(session, case_id))
    return {**verification, "records_match": not found, "mismatches": found}


async def mismatches(session, case: Case, entries: list[dict]) -> list[str]:
    """Plain names of what no longer matches. Empty means the stored records agree with the ledger."""
    alerts = list(await session.scalars(select(Alert).where(Alert.case_id == case.id)))
    received = [e for e in entries if e["action_type"] in RECEIVED]
    if not received:
        return ["received alerts"]
    try:
        found = _alert_checks(case, alerts, received)
        outputs = {e["action_type"]: e["output_json"] for e in entries}
        record, verdict, risk, degraded = _investigation(outputs)
        if (case.verdict, case.risk_score) != (verdict, risk):
            found.append("verdict or risk")
        if hc.normalize(case.investigation) != record or case.degraded != degraded:
            found.append("investigation record")
    except (KeyError, TypeError, ValueError):  # a record so altered that it cannot even be compared
        return ["stored records cannot be read"]
    if case.status not in _statuses(entries):
        found.append("status")
    decided = await session.scalars(select(ApprovalRequest).where(
        ApprovalRequest.case_id == case.id, ApprovalRequest.state == "DECIDED").order_by(ApprovalRequest.decided_at))
    shown = [[d.decision, d.actor, d.reason, d.result_status] for d in decided]
    logged = [[o["decision"], o["actor"], o["reason"], o["status"]] for o in
              (e["output_json"] for e in entries if e["action_type"].startswith("approval."))]
    if hc.normalize(shown) != logged:
        found.append("analyst decisions")
    return found
