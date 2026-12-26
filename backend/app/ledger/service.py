"""Transaction-safe append and verification. Callers own the transaction."""
import logging
import uuid
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import CaseChainHead, LedgerEntry
from app.ledger import hash_chain as hc

log = logging.getLogger("sentinel.ledger")


def init_head(session: AsyncSession, case_id: uuid.UUID) -> None:
    session.add(CaseChainHead(case_id=case_id, sequence_number=0, head_hash=hc.GENESIS))


def as_dict(entry: LedgerEntry) -> dict:
    return {
        "id": str(entry.id), "case_id": str(entry.case_id), "sequence_number": entry.sequence_number,
        "agent_name": entry.agent_name, "action_type": entry.action_type, "input_digest": entry.input_digest,
        "output_json": entry.output_json, "evidence_refs": entry.evidence_refs, "latency_ms": entry.latency_ms,
        "token_cost_usd": None if entry.token_cost_usd is None else f"{entry.token_cost_usd:.6f}",
        "created_at": hc.format_ts(entry.created_at), "previous_hash": entry.previous_hash,
        "entry_hash": entry.entry_hash,
    }


async def append(
    session: AsyncSession, case_id: uuid.UUID, *, agent_name: str, action_type: str, input_data, output: dict,
    evidence_refs=(), latency_ms: int = 0, token_cost_usd=None, node_key: str | None = None,
) -> LedgerEntry:
    """Append one entry. With `node_key`, a repeated call returns the existing entry."""
    head = await session.scalar(select(CaseChainHead).where(CaseChainHead.case_id == case_id).with_for_update())
    if head is None:
        raise LookupError(f"no chain head for case {case_id}")
    if node_key is not None:
        existing = await session.scalar(
            select(LedgerEntry).where(LedgerEntry.case_id == case_id, LedgerEntry.node_key == node_key))
        if existing is not None:
            return existing

    entry = LedgerEntry(
        id=uuid.uuid4(), case_id=case_id, sequence_number=head.sequence_number + 1, node_key=node_key,
        agent_name=agent_name, action_type=action_type, input_digest=hc.digest(input_data),
        output_json=hc.normalize(output), evidence_refs=hc.normalize(list(evidence_refs)), latency_ms=int(latency_ms),
        token_cost_usd=None if token_cost_usd is None else Decimal(f"{float(token_cost_usd):.6f}"),
        previous_hash=head.head_hash, created_at=datetime.now(timezone.utc), entry_hash="",
    )
    payload = {k: v for k, v in as_dict(entry).items() if k in hc.ENTRY_FIELDS}
    entry.entry_hash = hc.compute_hash(entry.previous_hash, payload)
    session.add(entry)
    head.sequence_number, head.head_hash = entry.sequence_number, entry.entry_hash
    await session.flush()
    log.info("ledger_head", extra={"case_id": str(case_id), "sequence": entry.sequence_number,
                                   "head_hash": entry.entry_hash})
    return entry


async def load_entries(session: AsyncSession, case_id: uuid.UUID) -> list[dict]:
    rows = await session.scalars(
        select(LedgerEntry).where(LedgerEntry.case_id == case_id).order_by(LedgerEntry.sequence_number)
        .execution_options(populate_existing=True))
    return [as_dict(r) for r in rows]


async def verify(session: AsyncSession, case_id: uuid.UUID) -> dict:
    # Lock the head so an append cannot land between reading the entries and reading the head.
    head = await session.scalar(
        select(CaseChainHead).where(CaseChainHead.case_id == case_id).with_for_update(read=True)
        .execution_options(populate_existing=True))
    entries = await load_entries(session, case_id)
    if head is None:
        return hc.verify_entries(entries, -1, "")
    return hc.verify_entries(entries, head.sequence_number, head.head_hash)
