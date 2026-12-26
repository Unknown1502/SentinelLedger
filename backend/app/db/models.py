"""Database schema (docs/05)."""
import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, MetaData, Numeric, String, Text,
    UniqueConstraint, func, text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

CASE_STATUSES = (
    "QUEUED", "INVESTIGATING", "AWAITING_APPROVAL", "ESCALATED", "CLOSED_BENIGN", "CONTAINMENT_APPROVED", "FAILED",
)
SEVERITIES = ("low", "medium", "high", "critical")


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention={
        "ix": "ix_%(table_name)s_%(column_0_N_name)s",
        "uq": "uq_%(table_name)s_%(column_0_N_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        "pk": "pk_%(table_name)s",
    })
    type_annotation_map = {datetime: DateTime(timezone=True), uuid.UUID: UUID(as_uuid=True), dict: JSONB, list: JSONB}


def pk() -> Mapped[uuid.UUID]:
    return mapped_column(primary_key=True, default=uuid.uuid4)


def created() -> Mapped[datetime]:
    return mapped_column(server_default=func.now())


def updated() -> Mapped[datetime]:
    return mapped_column(server_default=func.now(), onupdate=func.now())


def case_fk(**kwargs) -> Mapped[uuid.UUID]:
    return mapped_column(ForeignKey("cases.id", ondelete="RESTRICT"), **kwargs)


class BenchmarkRun(Base):
    __tablename__ = "benchmark_runs"
    id: Mapped[uuid.UUID] = pk()
    status: Mapped[str] = mapped_column(String(16))
    started_by: Mapped[str] = mapped_column(String(64))
    results: Mapped[dict | None]
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = created()
    finished_at: Mapped[datetime | None]
    __table_args__ = (CheckConstraint(_in("status", ("RUNNING", "COMPLETED", "FAILED")), name="status"),)


class Case(Base):
    __tablename__ = "cases"
    id: Mapped[uuid.UUID] = pk()
    title: Mapped[str] = mapped_column(String(300))
    status: Mapped[str] = mapped_column(String(24), default="QUEUED")
    severity: Mapped[str] = mapped_column(String(8))
    family: Mapped[str] = mapped_column(String(32))
    source: Mapped[str] = mapped_column(String(16))
    host: Mapped[str | None] = mapped_column(String(255))
    user_name: Mapped[str | None] = mapped_column(String(255))
    rule_id: Mapped[str | None] = mapped_column(String(128))
    event_time: Mapped[datetime]
    fingerprint: Mapped[str] = mapped_column(String(64))
    indicators: Mapped[list] = mapped_column(default=list)
    injection_detected: Mapped[bool] = mapped_column(Boolean, default=False)
    verdict: Mapped[str | None] = mapped_column(String(24))
    risk_score: Mapped[int | None] = mapped_column(Integer)
    degraded: Mapped[bool] = mapped_column(Boolean, default=False)
    investigation: Mapped[dict] = mapped_column(default=dict)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    lease_until: Mapped[datetime | None]
    last_error: Mapped[str | None] = mapped_column(String(500))
    prior_escalation: Mapped[bool] = mapped_column(Boolean, default=False)
    origin: Mapped[str] = mapped_column(String(16), default="live")
    benchmark_run_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("benchmark_runs.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = created()
    updated_at: Mapped[datetime] = updated()
    __table_args__ = (
        CheckConstraint(_in("status", CASE_STATUSES), name="status"),
        CheckConstraint(_in("severity", SEVERITIES), name="severity"),
        CheckConstraint("risk_score IS NULL OR risk_score BETWEEN 0 AND 100", name="risk_score"),
        CheckConstraint(_in("origin", ("live", "benchmark")), name="origin"),
        Index(None, "status", "created_at"),
        Index(None, "fingerprint", "status"),
        Index("uq_cases_open_fingerprint", "fingerprint", unique=True,
              postgresql_where=text("status IN ('QUEUED', 'INVESTIGATING')")),
    )


class Alert(Base):
    __tablename__ = "alerts"
    id: Mapped[uuid.UUID] = pk()
    case_id: Mapped[uuid.UUID] = case_fk(index=True)
    source: Mapped[str] = mapped_column(String(16))
    idempotency_key: Mapped[str] = mapped_column(String(200), unique=True)
    raw_payload: Mapped[dict]
    normalized: Mapped[dict]
    merged: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = created()


class LedgerEntry(Base):
    __tablename__ = "ledger_entries"
    id: Mapped[uuid.UUID] = pk()
    case_id: Mapped[uuid.UUID] = case_fk()
    sequence_number: Mapped[int] = mapped_column(Integer)
    node_key: Mapped[str | None] = mapped_column(String(128))
    agent_name: Mapped[str] = mapped_column(String(64))
    action_type: Mapped[str] = mapped_column(String(64))
    input_digest: Mapped[str] = mapped_column(String(64))
    output_json: Mapped[dict]
    evidence_refs: Mapped[list]
    latency_ms: Mapped[int] = mapped_column(Integer)
    token_cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(14, 6))
    previous_hash: Mapped[str] = mapped_column(String(64))
    entry_hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime]
    __table_args__ = (
        UniqueConstraint("case_id", "sequence_number"),
        UniqueConstraint("case_id", "entry_hash"),
        UniqueConstraint("case_id", "node_key"),
        CheckConstraint("sequence_number >= 1", name="sequence"),
    )


class CaseChainHead(Base):
    __tablename__ = "case_chain_heads"
    case_id: Mapped[uuid.UUID] = case_fk(primary_key=True)
    sequence_number: Mapped[int] = mapped_column(Integer, default=0)
    head_hash: Mapped[str] = mapped_column(String(64))
    updated_at: Mapped[datetime] = updated()


class IocCache(Base):
    __tablename__ = "ioc_cache"
    id: Mapped[uuid.UUID] = pk()
    namespace: Mapped[str] = mapped_column(String(8))
    provider: Mapped[str] = mapped_column(String(32))
    ioc_type: Mapped[str] = mapped_column(String(16))
    ioc_value: Mapped[str] = mapped_column(Text)
    ioc_hash: Mapped[str] = mapped_column(String(64))
    record: Mapped[dict]
    response_digest: Mapped[str] = mapped_column(String(64))
    fetched_at: Mapped[datetime]
    expires_at: Mapped[datetime]
    __table_args__ = (
        UniqueConstraint("namespace", "provider", "ioc_type", "ioc_hash"),
        CheckConstraint(_in("namespace", ("live", "sim")), name="namespace"),
    )


class ApiQuotaState(Base):
    __tablename__ = "api_quota_state"
    provider: Mapped[str] = mapped_column(String(40), primary_key=True)
    day: Mapped[date] = mapped_column(Date)
    day_count: Mapped[int] = mapped_column(Integer, default=0)
    blocked_until: Mapped[datetime | None]
    consecutive_failures: Mapped[int] = mapped_column(Integer, default=0)
    circuit_open_until: Mapped[datetime | None]
    last_outcome: Mapped[str | None] = mapped_column(String(32))
    updated_at: Mapped[datetime] = updated()
    __table_args__ = (CheckConstraint("day_count >= 0", name="day_count"),)


class ProviderRequestLog(Base):
    __tablename__ = "provider_request_logs"
    id: Mapped[uuid.UUID] = pk()
    provider: Mapped[str] = mapped_column(String(40))
    ioc_type: Mapped[str] = mapped_column(String(16))
    reserved_at: Mapped[datetime]
    outcome: Mapped[str] = mapped_column(String(32), default="reserved")
    http_status: Mapped[int | None] = mapped_column(Integer)
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    case_id: Mapped[uuid.UUID | None]
    __table_args__ = (Index(None, "provider", "reserved_at"),)


class AgentExecutionRun(Base):
    __tablename__ = "agent_execution_runs"
    id: Mapped[uuid.UUID] = pk()
    case_id: Mapped[uuid.UUID] = case_fk(index=True)
    node: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(16))
    started_at: Mapped[datetime]
    latency_ms: Mapped[int] = mapped_column(Integer)
    model: Mapped[str | None] = mapped_column(String(128))
    input_tokens: Mapped[int | None] = mapped_column(Integer)
    output_tokens: Mapped[int | None] = mapped_column(Integer)
    cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(14, 6))
    error: Mapped[str | None] = mapped_column(String(500))


class ApprovalRequest(Base):
    __tablename__ = "approval_requests"
    id: Mapped[uuid.UUID] = pk()
    case_id: Mapped[uuid.UUID] = case_fk(index=True)
    state: Mapped[str] = mapped_column(String(8), default="PENDING")
    previous_status: Mapped[str | None] = mapped_column(String(24))
    decision: Mapped[str | None] = mapped_column(String(24))
    actor: Mapped[str | None] = mapped_column(String(64))
    actor_role: Mapped[str | None] = mapped_column(String(16))
    reason: Mapped[str | None] = mapped_column(Text)
    result_status: Mapped[str | None] = mapped_column(String(24))
    created_at: Mapped[datetime] = created()
    decided_at: Mapped[datetime | None]
    __table_args__ = (
        CheckConstraint(_in("state", ("PENDING", "DECIDED")), name="state"),
        Index("uq_approval_requests_pending", "case_id", unique=True, postgresql_where=text("state = 'PENDING'")),
    )


class AnalystFeedback(Base):
    __tablename__ = "analyst_feedback"
    id: Mapped[uuid.UUID] = pk()
    case_id: Mapped[uuid.UUID] = case_fk(index=True)
    rule_id: Mapped[str | None] = mapped_column(String(128), index=True)
    family: Mapped[str] = mapped_column(String(32), index=True)
    label: Mapped[str] = mapped_column(String(24))
    rationale: Mapped[str] = mapped_column(Text)
    actor: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = created()
    __table_args__ = (CheckConstraint(_in("label", ("confirmed_threat", "false_positive", "escalated")), name="label"),)
