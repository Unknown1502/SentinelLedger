"""Every way a case can become CLOSED_BENIGN needs a policy decision or an analyst's override."""
import asyncio
import uuid

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError

from app.db.models import Case, LedgerEntry
from tests.samples import generic, wazuh

API = "/api/v1"
CLOSE = text("UPDATE cases SET status = 'CLOSED_BENIGN' WHERE id = :id")
DECIDE = {"reason": "a long enough reason"}


async def queued(api, alert=None, source="generic") -> str:
    response = await api.post(f"{API}/ingest", json={"source": source, "alert": alert or generic()},
                              headers=api.auth("ingest"))
    return response.json()["case_id"]


async def status_of(db, case_id) -> str:
    async with db() as s:
        return await s.scalar(select(Case.status).where(Case.id == uuid.UUID(case_id)))


@pytest.mark.parametrize("alert, investigate", [
    (generic(), False),                 # never investigated
    (generic(host=None), True),         # the policy gate said no
])
async def test_the_database_refuses_a_closure_without_a_record(api, db, alert, investigate):
    case_id = await queued(api, alert)
    if investigate:
        await api.worker.process_next()
    before = await status_of(db, case_id)
    with pytest.raises(DBAPIError, match="cannot be closed"):
        async with db() as s, s.begin():
            await s.execute(CLOSE, {"id": uuid.UUID(case_id)})
    assert await status_of(db, case_id) == before != "CLOSED_BENIGN"


@pytest.mark.parametrize("headers, expected", [
    ({}, 401), ({"Authorization": "Bearer " + "x" * 40}, 401), ("viewer", 403), ("ingest", 403),
])
async def test_an_unauthorised_override_changes_nothing(api, db, headers, expected):
    case_id = await queued(api, wazuh(), "wazuh")
    await api.worker.process_next()
    response = await api.post(f"{API}/cases/{case_id}/approve", json={"decision": "override_benign", **DECIDE},
                              headers=api.auth(headers) if isinstance(headers, str) else headers)
    assert response.status_code == expected
    assert await status_of(db, case_id) == "AWAITING_APPROVAL"
    async with db() as s:
        assert await s.scalar(select(func.count()).select_from(LedgerEntry).where(
            LedgerEntry.action_type.like("approval.%"))) == 0


async def test_concurrent_decisions_record_exactly_one(api, db):
    case_id = await queued(api, wazuh(), "wazuh")
    await api.worker.process_next()

    def decide(decision, role):
        return api.post(f"{API}/cases/{case_id}/approve", json={"decision": decision, **DECIDE},
                        headers=api.auth(role))

    responses = await asyncio.gather(
        decide("approve_containment", "analyst"), decide("override_benign", "admin"),
        decide("approve_containment", "admin"), decide("override_benign", "analyst"))
    assert sorted(r.status_code for r in responses) == [200, 409, 409, 409]
    async with db() as s:
        actions = (await s.scalars(select(LedgerEntry.action_type).where(
            LedgerEntry.action_type.like("approval.%")))).all()
    assert len(actions) == 1
    check = (await api.get(f"{API}/cases/{case_id}/verify-chain", headers=api.auth("viewer"))).json()
    assert check["valid"]
