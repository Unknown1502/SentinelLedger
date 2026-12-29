"""The HTTP contract (docs/06), against the real application, worker and database."""
import uuid

from sqlalchemy import func, select, text

from app.cases import queries
from app.db.models import AnalystFeedback, ApprovalRequest, ProviderRequestLog
from tests.samples import generic, wazuh

API = "/api/v1"


async def ingest(api, alert=None, source="generic", **headers):
    return await api.post(f"{API}/ingest", json={"source": source, "alert": alert or generic()},
                          headers={**api.auth("ingest"), **headers})


async def investigated(api, alert=None, source="generic") -> str:
    case_id = (await ingest(api, alert, source)).json()["case_id"]
    assert await api.worker.process_next() == case_id
    return case_id


async def decide(api, case_id, decision, role="analyst", reason="reviewed the evidence by hand"):
    return await api.post(f"{API}/cases/{case_id}/approve", json={"decision": decision, "reason": reason},
                          headers=api.auth(role))


async def test_ingest_is_202_then_200_for_the_same_delivery(api):
    first = await ingest(api)
    second = await ingest(api)
    assert first.status_code == 202 and second.status_code == 200
    assert first.json()["status"] == "QUEUED" and second.json()["duplicate"]
    assert second.json()["case_id"] == first.json()["case_id"]


async def test_reusing_an_idempotency_key_for_other_content_is_409(api):
    assert (await ingest(api, **{"Idempotency-Key": "delivery-0001"})).status_code == 202
    response = await ingest(api, generic(title="Something else"), **{"Idempotency-Key": "delivery-0001"})
    assert response.status_code == 409 and response.json()["error"]["code"] == "conflict"


async def test_case_list_is_paginated_and_filterable(api):
    for n in range(3):
        await ingest(api, generic(title=f"Nightly backup job {n}"))
    page = (await api.get(f"{API}/cases?limit=2", headers=api.auth("viewer"))).json()
    assert page["total"] == 3 and len(page["items"]) == 2 and page["limit"] == 2
    none = (await api.get(f"{API}/cases?status=CLOSED_BENIGN", headers=api.auth("viewer"))).json()
    assert none["total"] == 0
    for query in ("limit=101", "offset=-1", "status=NOPE"):
        assert (await api.get(f"{API}/cases?{query}", headers=api.auth("viewer"))).status_code == 422


async def test_detail_ledger_and_verification(api):
    case_id = await investigated(api)
    detail = (await api.get(f"{API}/cases/{case_id}", headers=api.auth("viewer"))).json()
    assert detail["status"] == "CLOSED_BENIGN" and detail["investigation"]["policy"]["auto_close"]
    entries = (await api.get(f"{API}/cases/{case_id}/ledger", headers=api.auth("viewer"))).json()["entries"]
    assert len(entries) == 6
    check = (await api.get(f"{API}/cases/{case_id}/verify-chain", headers=api.auth("viewer"))).json()
    assert check == {"valid": True, "broken_at_sequence": None, "expected_hash": None, "actual_hash": None,
                     "verified_entries": 6, "chain_head": entries[-1]["entry_hash"],
                     "records_match": True, "mismatches": []}


async def test_unknown_case_is_404_everywhere(api):
    missing = uuid.uuid4()
    for path in ("", "/ledger", "/verify-chain", "/replay"):
        response = await api.get(f"{API}/cases/{missing}{path}", headers=api.auth("viewer"))
        assert response.status_code == 404, path
    assert (await decide(api, missing, "escalate")).status_code == 404
    assert (await api.get(f"{API}/cases/not-a-uuid", headers=api.auth("viewer"))).status_code == 422


async def test_replay_uses_only_stored_records(api, db):
    case_id = await investigated(api, wazuh(), "wazuh")
    async with db() as s:
        before = await s.scalar(select(func.count()).select_from(ProviderRequestLog))
    replay = (await api.get(f"{API}/cases/{case_id}/replay", headers=api.auth("viewer"))).json()
    async with db() as s:
        assert await s.scalar(select(func.count()).select_from(ProviderRequestLog)) == before and before > 0
    assert replay["mode"] == "historical_replay" and replay["verification"]["valid"]
    assert replay["policy_recheck"] == {"recorded_auto_close": False, "recomputed_auto_close": False,
                                        "matches": True, "recorded_policy_version": 2}
    assert [step["action_type"] for step in replay["timeline"]][-1] == "policy.decided"


async def test_tampering_is_reported_and_blocks_replay(api, db):
    case_id = await investigated(api)
    async with db() as s, s.begin():
        await s.execute(text("SET LOCAL session_replication_role = replica"))  # a database administrator
        await s.execute(text("UPDATE ledger_entries SET output_json = jsonb_set(output_json, '{auto_close}', "
                             "'false') WHERE action_type = 'policy.decided'"))
    check = (await api.get(f"{API}/cases/{case_id}/verify-chain", headers=api.auth("viewer"))).json()
    assert check["valid"] is False and check["broken_at_sequence"] == 6
    assert (await api.get(f"{API}/cases/{case_id}/replay", headers=api.auth("viewer"))).status_code == 409


async def test_approval_records_the_decision_and_executes_nothing(api, db):
    case_id = await investigated(api, wazuh(), "wazuh")
    queue = (await api.get(f"{API}/approvals", headers=api.auth("viewer"))).json()["items"]
    assert [q["case_id"] for q in queue] == [case_id] and queue[0]["containment"]
    response = await decide(api, case_id, "approve_containment")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "CONTAINMENT_APPROVED" and body["previous_status"] == "AWAITING_APPROVAL"
    assert body["actor"] == "ana" and all(a["executed"] is False for a in body["containment"])
    entry = (await api.get(f"{API}/cases/{case_id}/ledger", headers=api.auth("viewer"))).json()["entries"][-1]
    assert entry["agent_name"] == "human:ana" and entry["action_type"] == "approval.approve_containment"
    assert (await api.get(f"{API}/cases/{case_id}/verify-chain", headers=api.auth("viewer"))).json()["valid"]
    async with db() as s:
        assert (await s.scalar(select(AnalystFeedback.label))) == "confirmed_threat"
    assert (await decide(api, case_id, "override_benign")).status_code == 409


async def test_escalated_cases_stay_in_the_queue_until_resolved(api, db):
    case_id = await investigated(api, wazuh(), "wazuh")
    assert (await decide(api, case_id, "escalate")).json()["status"] == "ESCALATED"
    queue = (await api.get(f"{API}/approvals", headers=api.auth("viewer"))).json()["items"]
    assert [q["status"] for q in queue] == ["ESCALATED"]
    assert (await decide(api, case_id, "escalate")).status_code == 409
    assert (await decide(api, case_id, "override_benign")).json()["status"] == "CLOSED_BENIGN"
    async with db() as s:
        rows = (await s.scalars(select(ApprovalRequest).order_by(ApprovalRequest.created_at))).all()
        assert [(r.state, r.decision) for r in rows] == [("DECIDED", "escalate"), ("DECIDED", "override_benign")]


async def test_a_long_queue_says_how_many_cases_are_waiting(api, monkeypatch):
    """Found by the 29 December acceptance run: 232 cases waiting, the dashboard said 200."""
    monkeypatch.setattr(queries, "QUEUE_LIMIT", 2, raising=False)
    for n in range(3):
        await investigated(api, wazuh(id=f"q-{n}", agent={"id": "001", "name": f"web-{n}"}), "wazuh")
    queue = (await api.get(f"{API}/approvals", headers=api.auth("viewer"))).json()
    assert len(queue["items"]) == 2 and queue["total"] == 3


async def test_a_queued_case_cannot_be_decided(api):
    case_id = (await ingest(api)).json()["case_id"]
    assert (await decide(api, case_id, "override_benign")).status_code == 409


async def test_containment_cannot_be_approved_when_none_was_drafted(api):
    case_id = await investigated(api, generic(host=None))
    assert (await decide(api, case_id, "approve_containment")).status_code == 409


async def test_analyst_feedback_reaches_the_next_similar_investigation(api, db):
    first = await investigated(api, generic(host=None))
    await decide(api, first, "override_benign", reason="scheduled job owned by the DBA team")
    seen = []
    model = api.worker.pipeline.investigator
    original = model.complete

    async def capture(**call):
        seen.append(call["user"])
        return await original(**call)

    model.complete = capture
    await investigated(api, generic(host=None, event_id="g-2", title="Nightly backup job repeated"))
    assert seen[0]["analyst_feedback_on_similar_cases"] == [
        {"label": "false_positive", "rationale": "scheduled job owned by the DBA team"}]


async def test_health_quota_stats_and_identity(api):
    await investigated(api, wazuh(), "wazuh")
    viewer = api.auth("viewer")
    assert (await api.get("/healthz")).json() == {"status": "ok"}
    assert (await api.get("/readyz")).json()["status"] == "ready"
    assert (await api.get(f"{API}/me", headers=viewer)).json() == {"actor": "vic", "role": "viewer"}

    providers = (await api.get(f"{API}/providers/health", headers=viewer)).json()
    by_name = {p["name"]: p for p in providers["providers"]}
    assert by_name["abuseipdb"]["simulated"] and by_name["abuseipdb"]["status"] == "ok"
    assert providers["models"]["investigator"] == "simulator:heuristic-v1"

    quota = (await api.get(f"{API}/quota-health", headers=viewer)).json()
    abuse = next(q for q in quota["providers"] if q["provider"] == "abuseipdb")
    assert quota["mode"] == "sim" and abuse["day_used"] == 1 and abuse["per_day"] == 1000

    stats = (await api.get(f"{API}/stats", headers=viewer)).json()
    assert stats["cases_by_status"]["AWAITING_APPROVAL"] == 1 and stats["cache"]["lookups"] >= 1
    assert stats["recent_events"][0]["action_type"] == "policy.decided"
    assert sum(b["count"] for b in stats["risk_distribution"]) == 1


async def test_openapi_documents_every_endpoint(api):
    paths = (await api.get("/openapi.json")).json()["paths"]
    for path in ("/api/v1/ingest", "/api/v1/cases", "/api/v1/cases/{case_id}", "/api/v1/cases/{case_id}/ledger",
                 "/api/v1/cases/{case_id}/verify-chain", "/api/v1/cases/{case_id}/replay",
                 "/api/v1/cases/{case_id}/approve", "/api/v1/quota-health", "/api/v1/providers/health",
                 "/api/v1/stats", "/api/v1/approvals", "/api/v1/me"):
        assert path in paths, path


async def test_replay_does_not_judge_an_older_policy_by_the_current_one(api, db, monkeypatch):
    """A recorded decision is history. Only the same policy version can confirm or contradict it."""
    case_id = await investigated(api, generic(host=None))
    monkeypatch.setattr("app.cases.replay.POLICY_VERSION", 3)
    replay = (await api.get(f"{API}/cases/{case_id}/replay", headers=api.auth("viewer"))).json()
    assert replay["policy_recheck"] == {"recorded_auto_close": False, "recomputed_auto_close": None,
                                        "matches": None, "recorded_policy_version": 2}
