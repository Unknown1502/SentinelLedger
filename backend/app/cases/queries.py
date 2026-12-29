"""Read models for the API. Every number is computed from stored rows."""
from sqlalchemy import case as when
from sqlalchemy import func, select, text

from app.db.models import CASE_STATUSES, SEVERITIES, Alert, ApprovalRequest, Case, LedgerEntry
from app.ledger.hash_chain import format_ts

ACTIVE = ("QUEUED", "INVESTIGATING", "AWAITING_APPROVAL", "ESCALATED")
RISK_BANDS = ((0, 24), (25, 49), (50, 74), (75, 100))


def _ts(value):
    return format_ts(value) if value else None


def summary(case: Case) -> dict:
    return {
        "id": str(case.id), "title": case.title, "status": case.status, "severity": case.severity,
        "family": case.family, "source": case.source, "host": case.host, "user": case.user_name,
        "rule_id": case.rule_id, "verdict": case.verdict, "risk_score": case.risk_score,
        "degraded": case.degraded, "injection_detected": case.injection_detected, "origin": case.origin,
        "event_time": _ts(case.event_time), "created_at": _ts(case.created_at), "updated_at": _ts(case.updated_at),
    }


async def list_cases(session, *, status, origin, limit, offset) -> dict:
    where = [Case.origin == origin] + ([Case.status == status] if status else [])
    total = await session.scalar(select(func.count()).select_from(Case).where(*where))
    rows = await session.scalars(
        select(Case).where(*where).order_by(Case.created_at.desc(), Case.id).limit(limit).offset(offset))
    return {"items": [summary(c) for c in rows], "total": total, "limit": limit, "offset": offset}


async def case_detail(session, case: Case, *, include_raw: bool) -> dict:
    alerts = await session.scalars(select(Alert).where(Alert.case_id == case.id).order_by(Alert.created_at))
    decisions = await session.scalars(
        select(ApprovalRequest).where(ApprovalRequest.case_id == case.id).order_by(ApprovalRequest.created_at))
    return {
        **summary(case), "indicators": case.indicators, "investigation": case.investigation,
        "attempts": case.attempts, "last_error": case.last_error,
        "alerts": [{"id": str(a.id), "source": a.source, "merged": a.merged, "received_at": _ts(a.created_at),
                    **({"raw_payload": a.raw_payload} if include_raw else {})} for a in alerts],
        "approvals": [{"state": d.state, "decision": d.decision, "actor": d.actor, "role": d.actor_role,
                       "reason": d.reason, "previous_status": d.previous_status, "result_status": d.result_status,
                       "decided_at": _ts(d.decided_at)} for d in decisions],
    }


QUEUE_LIMIT = 200


async def approval_queue(session) -> dict:
    """The first QUEUE_LIMIT waiting cases, and how many are waiting in all."""
    waiting = (ApprovalRequest.state == "PENDING", Case.origin == "live")
    total = await session.scalar(
        select(func.count()).select_from(ApprovalRequest).join(Case, Case.id == ApprovalRequest.case_id).where(*waiting))
    rank = when({name: i for i, name in enumerate(SEVERITIES)}, value=Case.severity)
    rows = await session.execute(
        select(ApprovalRequest, Case).join(Case, Case.id == ApprovalRequest.case_id)
        .where(*waiting)
        .order_by(rank.desc(), ApprovalRequest.created_at).limit(QUEUE_LIMIT))
    return {"total": total, "items": [{
        "case_id": str(c.id), "title": c.title, "status": c.status, "severity": c.severity, "verdict": c.verdict,
        "risk_score": c.risk_score, "degraded": c.degraded, "injection_detected": c.injection_detected,
        "waiting_since": _ts(r.created_at), "containment": c.investigation.get("containment", []),
        "recommended_next_action": c.investigation.get("investigator", {}).get("recommended_next_action"),
    } for r, c in rows]}


async def stats(session) -> dict:
    live = Case.origin == "live"

    async def counts(column) -> dict:
        rows = await session.execute(select(column, func.count()).where(live).group_by(column))
        return dict(rows.all())

    by_status = {s: 0 for s in CASE_STATUSES} | await counts(Case.status)
    by_severity = {s: 0 for s in SEVERITIES} | await counts(Case.severity)
    bands = []
    for low, high in RISK_BANDS:
        n = await session.scalar(select(func.count()).select_from(Case).where(live, Case.risk_score.between(low, high)))
        bands.append({"label": f"{low}-{high}", "count": n})
    lookups, hits = (await session.execute(text(
        "SELECT count(*), count(*) FILTER (WHERE r->>'from_cache' = 'true') "
        "FROM cases c, jsonb_array_elements(COALESCE(c.investigation->'evidence', '[]'::jsonb)) r "
        "WHERE c.origin = 'live' AND r->>'degraded' = 'false'"))).one()
    events = await session.execute(
        select(LedgerEntry).join(Case, Case.id == LedgerEntry.case_id).where(live)
        .order_by(LedgerEntry.created_at.desc()).limit(20))
    return {
        "cases_by_status": by_status, "cases_by_severity": by_severity,
        "active_cases": sum(by_status[s] for s in ACTIVE), "risk_distribution": bands,
        "cache": {"lookups": lookups, "hits": hits, "hit_ratio": round(hits / lookups, 3) if lookups else None},
        "recent_events": [{
            "case_id": str(e.case_id), "sequence_number": e.sequence_number, "agent_name": e.agent_name,
            "action_type": e.action_type, "created_at": _ts(e.created_at), "entry_hash": e.entry_hash,
        } for e in events.scalars()],
    }
