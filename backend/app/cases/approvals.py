"""Human decisions (FR-018). Nothing here executes containment; approval is a recorded decision."""
import uuid
from datetime import datetime, timezone

from sqlalchemy import select

from app.api.errors import ApiError
from app.db.models import AnalystFeedback, ApprovalRequest, Case
from app.ledger import service as ledger
from app.ledger.hash_chain import format_ts

TRANSITIONS = {
    "approve_containment": ({"AWAITING_APPROVAL", "ESCALATED"}, "CONTAINMENT_APPROVED", "confirmed_threat"),
    "override_benign": ({"AWAITING_APPROVAL", "ESCALATED"}, "CLOSED_BENIGN", "false_positive"),
    "escalate": ({"AWAITING_APPROVAL", "FAILED"}, "ESCALATED", "escalated"),
}


async def decide(db, case_id: uuid.UUID, *, actor: str, role: str, decision: str, reason: str) -> dict:
    allowed, result_status, label = TRANSITIONS[decision]
    async with db() as session, session.begin():
        # Lock order matches ingestion: case row, then chain head.
        case = await session.get(Case, case_id, with_for_update=True)
        if case is None:
            raise ApiError(404, "case not found")
        previous = case.status
        if previous not in allowed:
            raise ApiError(409, f"cannot {decision} a case in state {previous}")
        containment = case.investigation.get("containment", [])
        if decision == "approve_containment" and not containment:
            raise ApiError(409, "no containment draft exists for this case")

        now = datetime.now(timezone.utc)
        request = await session.scalar(select(ApprovalRequest).where(
            ApprovalRequest.case_id == case_id, ApprovalRequest.state == "PENDING").with_for_update())
        if request is None:
            request = ApprovalRequest(case_id=case_id)
            session.add(request)
        request.state, request.decision, request.reason = "DECIDED", decision, reason
        request.actor, request.actor_role, request.decided_at = actor, role, now
        request.previous_status, request.result_status = previous, result_status
        await session.flush()

        case.status = result_status
        if decision == "escalate":
            case.prior_escalation = True
            session.add(ApprovalRequest(case_id=case_id, state="PENDING"))
        session.add(AnalystFeedback(case_id=case_id, rule_id=case.rule_id, family=case.family, label=label,
                                    rationale=reason, actor=actor))
        record = {
            "case_id": str(case_id), "decision": decision, "actor": actor, "role": role, "reason": reason,
            "previous_status": previous, "status": result_status, "decided_at": format_ts(now),
            "containment": [{**a, "approved": decision == "approve_containment", "executed": False}
                            for a in containment],
        }
        await ledger.append(session, case_id, agent_name=f"human:{actor}", action_type=f"approval.{decision}",
                            input_data={"decision": decision, "reason": reason}, output=record)
        return record
