"""The /api/v1 surface (docs/06). Handlers authenticate, validate and delegate."""
import asyncio
import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select

from app.api.auth import Actor, read_access, require
from app.api.errors import ApiError
from app.cases import approvals, consistency, health, queries, replay
from app.db.models import CASE_STATUSES, BenchmarkRun, Case
from app.ledger import service as ledger
from app.security.limits import PayloadError, printable
from app.services import benchmark
from app.services.ingestion import IdempotencyConflict, ingest

router = APIRouter(prefix="/api/v1")
Status = Literal[CASE_STATUSES]


class IngestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: Literal["wazuh", "sigma", "generic"]
    alert: dict


class IngestResponse(BaseModel):
    case_id: uuid.UUID
    alert_id: uuid.UUID
    status: str
    duplicate: bool
    merged: bool


class DecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")  # the actor comes from the token, never from the body
    decision: Literal["approve_containment", "override_benign", "escalate"]
    reason: str = Field(min_length=10, max_length=2000)

    @field_validator("reason", mode="before")
    @classmethod
    def storable(cls, value):
        return printable(value) if isinstance(value, str) else value


class Verification(BaseModel):
    valid: bool
    broken_at_sequence: int | None
    expected_hash: str | None
    actual_hash: str | None
    verified_entries: int
    chain_head: str
    records_match: bool  # do the case, alerts and decisions shown still agree with the ledger?
    mismatches: list[str]


def _state(request: Request):
    return request.app.state.sentinel


async def _case(session, case_id: uuid.UUID) -> Case:
    case = await session.get(Case, case_id)
    if case is None:
        raise ApiError(404, "case not found")
    return case


@router.post("/ingest", status_code=202, response_model=IngestResponse)
async def ingest_alert(
    body: IngestRequest, request: Request, response: Response,
    idempotency_key: Annotated[str | None, Header(min_length=8, max_length=128)] = None,
    actor: Actor = Depends(require("ingest", "admin")),
):
    try:
        result = await ingest(_state(request).db, body.source, body.alert, idempotency_key=idempotency_key)
    except PayloadError as exc:
        raise ApiError(422, str(exc)) from None
    except IdempotencyConflict as exc:
        raise ApiError(409, str(exc)) from None
    if result["duplicate"]:
        response.status_code = 200
    return result


@router.get("/cases")
async def list_cases(
    request: Request, actor: Actor = Depends(read_access), status: Status | None = None,
    origin: Literal["live", "benchmark"] = "live",
    limit: Annotated[int, Query(ge=1, le=100)] = 25, offset: Annotated[int, Query(ge=0)] = 0,
):
    async with _state(request).db() as s:
        return await queries.list_cases(s, status=status, origin=origin, limit=limit, offset=offset)


@router.get("/cases/{case_id}")
async def get_case(case_id: uuid.UUID, request: Request, actor: Actor = Depends(read_access)):
    async with _state(request).db() as s, s.begin():
        await _case(s, case_id)
        found = (await consistency.check(s, case_id))["mismatches"]
        detail = await queries.case_detail(s, await _case(s, case_id), include_raw=actor.role in ("analyst", "admin"))
        return {**detail, "record_mismatches": found}


@router.get("/cases/{case_id}/ledger")
async def get_ledger(case_id: uuid.UUID, request: Request, actor: Actor = Depends(read_access)):
    async with _state(request).db() as s:
        await _case(s, case_id)
        return {"case_id": str(case_id), "entries": await ledger.load_entries(s, case_id)}


@router.get("/cases/{case_id}/verify-chain", response_model=Verification)
async def verify_chain(case_id: uuid.UUID, request: Request, actor: Actor = Depends(read_access)):
    async with _state(request).db() as s, s.begin():
        await _case(s, case_id)
        return await consistency.check(s, case_id)


@router.get("/cases/{case_id}/replay")
async def replay_case(case_id: uuid.UUID, request: Request, actor: Actor = Depends(read_access)):
    async with _state(request).db() as s, s.begin():
        await _case(s, case_id)
        return await replay.replay(s, case_id)


@router.post("/cases/{case_id}/approve")
async def approve(case_id: uuid.UUID, body: DecisionRequest, request: Request,
                  actor: Actor = Depends(require("analyst", "admin"))):
    return await approvals.decide(_state(request).db, case_id, actor=actor.name, role=actor.role,
                                  decision=body.decision, reason=body.reason)


@router.get("/approvals")
async def approval_queue(request: Request, actor: Actor = Depends(read_access)):
    async with _state(request).db() as s:
        return await queries.approval_queue(s)


@router.get("/stats")
async def stats(request: Request, actor: Actor = Depends(read_access)):
    async with _state(request).db() as s:
        return await queries.stats(s)


@router.get("/quota-health")
async def quota_health(request: Request, actor: Actor = Depends(read_access)):
    return await health.quota(_state(request).broker)


@router.get("/providers/health")
async def providers_health(request: Request, actor: Actor = Depends(read_access)):
    state = _state(request)
    return await health.providers(state.broker, state.investigator, state.skeptic)


@router.get("/me")
async def me(actor: Actor = Depends(require("ingest", "viewer", "analyst", "admin"))):
    return {"actor": actor.name, "role": actor.role}


class BenchmarkRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    models: Literal["simulator", "configured"] = "simulator"  # "configured" may cost money


@router.post("/benchmark/run", status_code=202)
async def run_benchmark(request: Request, body: BenchmarkRequest | None = None,
                        actor: Actor = Depends(require("admin"))):
    state = _state(request)
    if state.settings.app_env == "production":
        raise ApiError(403, "benchmark runs are disabled in production")
    if not state.settings.benchmark_enabled:
        raise ApiError(403, "benchmark runs are disabled on this deployment")
    configured = body is not None and body.models == "configured"
    try:
        run_id = await benchmark.start(state.db, actor.name)
    except benchmark.AlreadyRunning:
        raise ApiError(409, "a benchmark is already running") from None
    task = asyncio.create_task(benchmark.execute(
        state.db, state.checkpointer, state.settings, run_id,
        investigator=state.investigator if configured else None,
        skeptic=state.skeptic if configured else None))
    state.background.add(task)
    task.add_done_callback(state.background.discard)
    return {"run_id": str(run_id), "status": "RUNNING"}


@router.get("/benchmark")
async def list_benchmarks(request: Request, actor: Actor = Depends(read_access)):
    async with _state(request).db() as s:
        rows = await s.scalars(select(BenchmarkRun).order_by(BenchmarkRun.created_at.desc()).limit(10))
        return {"items": [benchmark.as_dict(r) for r in rows]}


@router.get("/benchmark/{run_id}")
async def get_benchmark(run_id: uuid.UUID, request: Request, actor: Actor = Depends(read_access)):
    async with _state(request).db() as s:
        run = await s.get(BenchmarkRun, run_id)
        if run is None:
            raise ApiError(404, "benchmark run not found")
        return benchmark.as_dict(run)
