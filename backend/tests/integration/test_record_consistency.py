"""The case page reads ordinary tables. Verification must notice when they stop matching the ledger.

Found by the 29 December acceptance run (F1): the application role could rewrite the stored alert, verdict,
reasoning or status while Verify reported the chain intact.
"""
import pytest
from sqlalchemy import text

from tests.samples import generic

API = "/api/v1"


async def investigated(api, alert=None) -> str:
    sent = await api.post(f"{API}/ingest", json={"source": "generic", "alert": alert or generic()},
                          headers=api.auth("ingest"))
    assert sent.status_code == 202, sent.text
    while await api.worker.process_next():
        pass
    return sent.json()["case_id"]


async def verdict(api, case_id) -> tuple[dict, dict]:
    check = (await api.get(f"{API}/cases/{case_id}/verify-chain", headers=api.auth("viewer"))).json()
    detail = (await api.get(f"{API}/cases/{case_id}", headers=api.auth("viewer"))).json()
    return check, detail


async def test_untouched_cases_match_their_ledger(api):
    closed = await investigated(api)
    unsure = generic(title="Privilege change outside a maintenance window", severity="high", rule_id="iam-9")
    waiting = await investigated(api, unsure)
    assert (await verdict(api, closed))[1]["status"] == "CLOSED_BENIGN"
    assert (await verdict(api, waiting))[1]["status"] == "AWAITING_APPROVAL"
    merged = await investigated(api, {**unsure, "event_id": "sent-again"})  # merged after the decision
    queued = (await api.post(f"{API}/ingest", json={"source": "generic", "alert": generic(title="Queued", rule_id="q-1")},
                             headers=api.auth("ingest"))).json()["case_id"]
    assert merged == waiting
    for case_id in (closed, waiting, queued):
        check, detail = await verdict(api, case_id)
        assert check["valid"] and check["records_match"] and check["mismatches"] == [], check
        assert detail["record_mismatches"] == []
    for decision in ("escalate", "override_benign"):
        done = await api.post(f"{API}/cases/{waiting}/approve", headers=api.auth("analyst"),
                              json={"decision": decision, "reason": "Reason with an accent: café."})
        assert done.status_code == 200, done.text
        assert (await verdict(api, waiting))[0]["records_match"]


@pytest.mark.parametrize(("statement", "expected"), [
    ("update alerts set raw_payload = jsonb_set(raw_payload, '{title}', '\"forged\"') where case_id = :id",
     "original alert"),
    ("update cases set title = 'forged' where id = :id", "case summary"),
    ("update cases set host = 'forged' where id = :id", "case summary"),
    ("update cases set indicators = '[]' where id = :id", "indicators"),
    ("update cases set verdict = 'benign' where id = :id", "verdict or risk"),
    ("update cases set risk_score = 1 where id = :id", "verdict or risk"),
    ("update cases set investigation = jsonb_set(investigation, '{investigator,rationale}', '\"forged\"') "
     "where id = :id", "investigation record"),
    ("update cases set investigation = jsonb_set(investigation, '{evidence}', '[]') where id = :id",
     "investigation record"),
    ("update cases set event_time = event_time + interval '1 day' where id = :id", "case summary"),
    ("update cases set degraded = not degraded where id = :id", "investigation record"),
    ("update cases set status = 'CONTAINMENT_APPROVED' where id = :id", "status"),
    ("update approval_requests set reason = 'forged reason', state = 'DECIDED', actor = 'ana', "
     "decision = 'escalate', result_status = 'ESCALATED', decided_at = now() where case_id = :id",
     "analyst decisions"),
])
async def test_rewritten_records_are_reported(api, db, statement, expected):
    alert = generic()
    alert["fields"] = {"src_ip": "185.220.101.5"}
    case_id = await investigated(api, alert)
    async with db() as s, s.begin():
        assert (await s.execute(text(statement), {"id": case_id})).rowcount == 1
    check, detail = await verdict(api, case_id)
    assert check["valid"], "the ledger itself was not touched"
    assert not check["records_match"] and expected in check["mismatches"], check["mismatches"]
    assert expected in detail["record_mismatches"]


async def test_a_broken_chain_is_also_reported_on_the_case(api, db):
    case_id = await investigated(api)
    async with db() as s, s.begin():
        await s.execute(text("SET LOCAL session_replication_role = replica"))
        await s.execute(text("update ledger_entries set latency_ms = latency_ms + 1 "
                             "where case_id = :id and sequence_number = 2"), {"id": case_id})
    check, detail = await verdict(api, case_id)
    assert not check["valid"] and "ledger chain" in detail["record_mismatches"]
