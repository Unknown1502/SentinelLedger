"""TEST-001, TEST-002, TEST-003."""
import asyncio

import pytest
from sqlalchemy import func, select

from app.db.models import Alert, Case
from app.services.adapters import PayloadError
from app.services.ingestion import IdempotencyConflict, ingest
from tests.samples import generic, sigma, wazuh


async def counts(db):
    async with db() as s:
        return (await s.scalar(select(func.count(Case.id))), await s.scalar(select(func.count(Alert.id))))


@pytest.mark.parametrize("source, payload", [("wazuh", wazuh()), ("sigma", sigma()), ("generic", generic())])
async def test_valid_alert_creates_a_queued_case(db, source, payload):
    result = await ingest(db, source, payload)
    assert result["status"] == "QUEUED" and not result["duplicate"]
    assert await counts(db) == (1, 1)


@pytest.mark.parametrize(
    "source, payload",
    [
        ("wazuh", {"hello": "world"}),
        ("wazuh", generic()),
        ("sigma", {"title": "x"}),
        ("generic", {**generic(), "timestamp": "yesterday"}),
        ("generic", {**generic(), "severity": "apocalyptic"}),
        ("generic", {**generic(), "fields": {"x": "y" * 20000}}),
        ("carrier-pigeon", generic()),
    ],
)
async def test_malformed_or_unrecognised_payloads_are_rejected(db, source, payload):
    with pytest.raises(PayloadError):
        await ingest(db, source, payload)
    assert await counts(db) == (0, 0)


async def test_concurrent_redelivery_creates_one_case(db):
    results = await asyncio.gather(*[ingest(db, "wazuh", wazuh()) for _ in range(8)])
    assert len({r["case_id"] for r in results}) == 1
    assert sum(not r["duplicate"] for r in results) == 1
    assert await counts(db) == (1, 1)


async def test_near_duplicate_merges_and_different_content_does_not(db):
    first = await ingest(db, "generic", generic(event_id="a"))
    same = await ingest(db, "generic", generic(event_id="b"))
    other = await ingest(db, "generic", generic(event_id="c", fields={"note": "something else"}))
    assert same["merged"] and same["case_id"] == first["case_id"]
    assert not other["merged"] and other["case_id"] != first["case_id"]
    assert await counts(db) == (2, 3)


async def test_reusing_an_idempotency_key_for_other_content_conflicts(db):
    await ingest(db, "generic", generic(), idempotency_key="delivery-0001")
    with pytest.raises(IdempotencyConflict):
        await ingest(db, "generic", generic(title="different"), idempotency_key="delivery-0001")


async def test_alerts_that_differ_beyond_the_title_cut_are_not_merged(db):
    """T-04: only alerts identical apart from delivery id and timestamp may merge."""
    title = "Nightly backup job finished " + "." * 300
    first = await ingest(db, "generic", generic(event_id="a-1", title=title + " first"))
    second = await ingest(db, "generic", generic(event_id="a-2", title=title + " and something else"))
    assert not second["merged"] and second["case_id"] != first["case_id"]
