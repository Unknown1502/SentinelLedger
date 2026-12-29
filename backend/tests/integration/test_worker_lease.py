"""A dead worker's case must be picked up soon, and a live worker's case must not be taken from it.

Found by the 29 December acceptance run (F2): after a restart an investigation sat for 15 minutes.
"""
import asyncio
import uuid
from datetime import datetime, timedelta, timezone

from app.db.models import Case
from app.services import worker as worker_module
from app.services.ingestion import ingest
from app.services.llm import Completion, SimulatorLLM
from tests.integration.test_workflow import checkpointer, make_worker  # noqa: F401  (fixtures)
from tests.samples import generic


class Slow(SimulatorLLM):
    async def complete(self, **kwargs) -> Completion:
        await asyncio.sleep(1.5)
        return await super().complete(**kwargs)


async def test_an_abandoned_case_is_reclaimable_within_two_minutes(db, make_worker):
    worker = make_worker()
    case_id = (await ingest(db, "generic", generic()))["case_id"]
    assert str(await worker.claim()) == case_id  # claimed, then the process "dies"
    async with db() as s:
        lease = (await s.get(Case, uuid.UUID(str(case_id)))).lease_until
    assert lease - datetime.now(timezone.utc) <= timedelta(minutes=2)


async def test_a_working_worker_keeps_its_lease(db, make_worker, monkeypatch):
    monkeypatch.setattr(worker_module, "LEASE", timedelta(seconds=1))
    monkeypatch.setattr(worker_module, "RENEW_SECONDS", 0.2, raising=False)  # absent without the fix
    worker, other = make_worker(investigator=Slow(), skeptic=Slow()), make_worker()
    await ingest(db, "generic", generic())
    running = asyncio.create_task(worker.process_next())
    for _ in range(4):
        await asyncio.sleep(0.6)  # each check is well past the original one-second lease
        assert await other.claim() is None, "a live investigation was taken over"
    case_id = await running
    async with db() as s:
        case = await s.get(Case, uuid.UUID(str(case_id)))
    assert case.status != "INVESTIGATING" and case.attempts == 1 and case.lease_until is None
