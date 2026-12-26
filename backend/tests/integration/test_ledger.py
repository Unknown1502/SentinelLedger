"""TEST-022, TEST-023, TEST-024."""
import asyncio

import pytest
from sqlalchemy import text

from app.ledger import service as ledger
from app.services.ingestion import ingest
from tests.samples import generic


async def new_case(db):
    return (await ingest(db, "generic", generic()))["case_id"]


async def add(db, case_id, action, **kw):
    async with db() as s, s.begin():
        entry = await ledger.append(s, case_id, agent_name="test", action_type=action,
                                    input_data={"a": action}, output={"action": action, "score": 0.1 + 0.2}, **kw)
        return entry.sequence_number


async def verify(db, case_id):
    async with db() as s:
        return await ledger.verify(s, case_id)


async def tamper(db, sql, **params):
    """Simulate a privileged administrator: skip the append-only triggers."""
    async with db() as s, s.begin():
        await s.execute(text("SET LOCAL session_replication_role = replica"))
        await s.execute(text(sql), params)


async def test_chain_survives_a_database_round_trip(db):
    case_id = await new_case(db)
    for i in range(3):
        await add(db, case_id, f"step-{i}", token_cost_usd=0.000123)
    result = await verify(db, case_id)
    assert result["valid"] and result["verified_entries"] == 4  # ingestion writes the first entry


async def test_concurrent_appends_are_gap_free(db):
    case_id = await new_case(db)
    sequences = await asyncio.gather(*[add(db, case_id, f"c-{i}") for i in range(20)])
    assert sorted(sequences) == list(range(2, 22))
    assert (await verify(db, case_id))["valid"]


async def test_same_node_key_is_appended_once(db):
    case_id = await new_case(db)
    assert await add(db, case_id, "x", node_key="run1:triage") == await add(db, case_id, "x", node_key="run1:triage")
    assert (await verify(db, case_id))["verified_entries"] == 2


@pytest.mark.parametrize("sql", [
    "UPDATE ledger_entries SET action_type = 'x'",
    "DELETE FROM ledger_entries",
    "TRUNCATE ledger_entries",
])
async def test_application_cannot_change_the_ledger(db, sql):
    await new_case(db)
    with pytest.raises(Exception, match="append-only"):
        async with db() as s, s.begin():
            await s.execute(text(sql))


@pytest.mark.parametrize("sql, broken_at", [
    ("UPDATE ledger_entries SET output_json = '{\"action\": \"forged\"}' WHERE sequence_number = 2", 2),
    ("UPDATE ledger_entries SET created_at = created_at + interval '1 second' WHERE sequence_number = 1", 1),
    ("DELETE FROM ledger_entries WHERE sequence_number = 2", 2),
    ("DELETE FROM ledger_entries WHERE sequence_number = 3", 3),
])
async def test_tampering_is_detected(db, sql, broken_at):
    case_id = await new_case(db)
    await add(db, case_id, "two")
    await add(db, case_id, "three")
    await tamper(db, sql)
    result = await verify(db, case_id)
    assert not result["valid"] and result["broken_at_sequence"] == broken_at
