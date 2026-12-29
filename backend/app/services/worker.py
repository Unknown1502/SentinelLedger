"""Claim queued cases and run the workflow. PostgreSQL row locks are the queue (ADR-003)."""
import asyncio
import logging
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, or_, select, update

from app.agents.graph import Pipeline
from app.db.models import Case
from app.ledger import service as ledger

log = logging.getLogger("sentinel.worker")

MAX_ATTEMPTS = 3
# A working worker renews its lease, so the lease only has to outlast a few missed renewals. That is also how
# long a case waits after its worker dies.
LEASE = timedelta(seconds=90)
RENEW_SECONDS = 20.0
IDLE_SECONDS = 1.0
AFTER_FAILURE_SECONDS = 5.0


class Worker:
    def __init__(self, db, checkpointer, broker, investigator, skeptic, *, min_confidence: float,
                 input_usd_per_mtok: float | None = None, output_usd_per_mtok: float | None = None,
                 origin: str | None = None, run_id: uuid.UUID | None = None, profiles=None):
        """`origin`/`run_id` restrict the worker to one benchmark run."""
        self.db, self.origin, self.run_id = db, origin, run_id
        self.pipeline = Pipeline(
            db, broker, investigator, skeptic, min_confidence=min_confidence,
            input_usd_per_mtok=input_usd_per_mtok, output_usd_per_mtok=output_usd_per_mtok, profiles=profiles)
        self.graph = self.pipeline.graph().compile(checkpointer=checkpointer)
        self.failed_last = False

    async def claim(self) -> uuid.UUID | None:
        while True:
            now = datetime.now(timezone.utc)
            query = select(Case).where(or_(
                Case.status == "QUEUED", and_(Case.status == "INVESTIGATING", Case.lease_until < now)))
            if self.run_id is None:
                query = query.where(Case.benchmark_run_id.is_(None))
            else:
                query = query.where(Case.benchmark_run_id == self.run_id)
            async with self.db() as s, s.begin():
                case = await s.scalar(query.order_by(Case.created_at).limit(1).with_for_update(skip_locked=True))
                if case is None:
                    return None
                if case.attempts >= MAX_ATTEMPTS:  # abandoned by a dead worker on its last attempt
                    case.status, case.lease_until = "FAILED", None
                    case.last_error = case.last_error or "lease expired"
                    await ledger.append(
                        s, case.id, agent_name="worker", action_type="investigation.abandoned",
                        input_data={"attempts": case.attempts}, output={"attempts": case.attempts})
                    continue
                case.status, case.attempts, case.lease_until = "INVESTIGATING", case.attempts + 1, now + LEASE
                return case.id

    async def process_next(self) -> str | None:
        case_id = await self.claim()
        if case_id is None:
            return None
        self.failed_last = False
        config = {"configurable": {"thread_id": str(case_id)}}
        renewing = asyncio.create_task(self._keep_lease(case_id))
        try:
            snapshot = await self.graph.aget_state(config)
            await self.graph.ainvoke(None if snapshot.next else {"case_id": str(case_id)}, config)
        except Exception as exc:
            self.failed_last = True
            log.exception("investigation_failed", extra={"case_id": str(case_id)})
            await self._record_failure(case_id, type(exc).__name__)
        finally:
            renewing.cancel()
        return str(case_id)

    async def _keep_lease(self, case_id: uuid.UUID) -> None:
        while True:
            await asyncio.sleep(RENEW_SECONDS)
            try:
                async with self.db() as s, s.begin():
                    await s.execute(update(Case).where(Case.id == case_id, Case.status == "INVESTIGATING")
                                    .values(lease_until=datetime.now(timezone.utc) + LEASE))
            except Exception:  # database outage: keep trying while the investigation is still running
                log.exception("lease_renewal_failed", extra={"case_id": str(case_id)})

    async def _record_failure(self, case_id: uuid.UUID, error: str) -> None:
        # Only the exception type is stored: messages can carry payload fragments or credentials.
        async with self.db() as s, s.begin():
            case = await s.get(Case, case_id, with_for_update=True)
            if case.status != "INVESTIGATING":
                return
            case.status = "FAILED" if case.attempts >= MAX_ATTEMPTS else "QUEUED"
            case.last_error, case.lease_until = error, None
            await ledger.append(
                s, case.id, agent_name="worker", action_type="investigation.failed",
                input_data={"attempt": case.attempts},
                output={"attempt": case.attempts, "error": error, "status": case.status})

    async def run_forever(self, stop: asyncio.Event) -> None:
        while not stop.is_set():
            try:
                worked = await self.process_next()
                delay = AFTER_FAILURE_SECONDS if self.failed_last else 0 if worked else IDLE_SECONDS
            except Exception:  # database outage and the like: log, back off, keep serving
                log.exception("worker_loop_error")
                delay = AFTER_FAILURE_SECONDS
            if delay:
                try:
                    await asyncio.wait_for(stop.wait(), delay)
                except TimeoutError:
                    pass
