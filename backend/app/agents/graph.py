"""The investigation workflow (ADR-002): a fixed LangGraph pipeline with PostgreSQL checkpoints.

The ledger is the source of truth for what a stage produced. A stage that already has a ledger entry
returns that entry, so a resumed run never repeats a paid call or records two different answers.
"""
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from sqlalchemy import select

from app.agents import containment, model_stages, triage
from app.agents.enrichment import enrich
from app.agents.policy_gate import POLICY_VERSION, evaluate
from app.db.models import AgentExecutionRun, ApprovalRequest, Case, LedgerEntry
from app.ledger import service as ledger
from app.security.content import UNKNOWN, Profiles


class State(TypedDict, total=False):
    case_id: str
    bundle: dict
    pack: dict
    investigation: dict
    review: dict
    decision: dict


@dataclass
class Step:
    output: dict
    input_data: object
    evidence_refs: list = field(default_factory=list)
    usage: dict = field(default_factory=dict)


class Pipeline:
    def __init__(self, db, broker, investigator, skeptic, *, min_confidence: float,
                 input_usd_per_mtok: float | None = None, output_usd_per_mtok: float | None = None,
                 profiles: Profiles | None = None):
        self.db, self.broker = db, broker
        self.profiles = profiles or Profiles({})  # no approvals: nothing closes automatically
        self.investigator, self.skeptic = investigator, skeptic
        self.min_confidence = min_confidence
        self.prices = (input_usd_per_mtok, output_usd_per_mtok)

    def _cost(self, usage: dict) -> float | None:
        tokens = (usage.get("input_tokens"), usage.get("output_tokens"))
        if None in tokens or None in self.prices:
            return None
        return (tokens[0] * self.prices[0] + tokens[1] * self.prices[1]) / 1_000_000

    async def _step(self, case_id: str, node: str, agent: str, action: str, compute, on_commit=None) -> dict:
        cid = uuid.UUID(case_id)
        async with self.db() as s:
            done = await s.scalar(select(LedgerEntry.output_json).where(
                LedgerEntry.case_id == cid, LedgerEntry.node_key == node))
        if done is not None:
            return done

        started_at, started = datetime.now(timezone.utc), time.monotonic()

        def run(status, usage, cost, error=None):
            return AgentExecutionRun(
                case_id=cid, node=agent, status=status, started_at=started_at,
                latency_ms=int((time.monotonic() - started) * 1000), model=usage.get("model"),
                input_tokens=usage.get("input_tokens"), output_tokens=usage.get("output_tokens"),
                cost_usd=cost, error=error)

        try:
            step = await compute()
        except Exception as exc:
            async with self.db() as s, s.begin():
                s.add(run("error", {}, None, type(exc).__name__))
            raise

        cost = self._cost(step.usage)
        async with self.db() as s, s.begin():
            case = await s.get(Case, cid, with_for_update=True)
            entry = await ledger.append(
                s, cid, agent_name=agent, action_type=action, input_data=step.input_data, output=step.output,
                evidence_refs=step.evidence_refs, latency_ms=int((time.monotonic() - started) * 1000),
                token_cost_usd=cost, node_key=node)
            s.add(run("ok", step.usage, cost, "; ".join(step.usage.get("errors") or [])[:500] or None))
            if on_commit and case.status == "INVESTIGATING":
                on_commit(s, case, entry.output_json)
            return entry.output_json

    async def triage(self, state: State) -> State:
        async def compute():
            async with self.db() as s:
                case = await s.get(Case, uuid.UUID(state["case_id"]))
                bundle = await triage.build_bundle(s, case)
                alert = await triage.first_alert(s, case.id)
            bundle["content"] = self.profiles.assess(alert.source, case.rule_id, alert.raw_payload)
            return Step(bundle, alert.raw_payload)

        return {"bundle": await self._step(state["case_id"], "triage", "triage", "triage.completed", compute)}

    async def enrichment(self, state: State) -> State:
        async def compute():
            pack = await enrich(self.broker, state["bundle"])
            return Step(pack, state["bundle"]["indicators"], [r["evidence_id"] for r in pack["records"]])

        return {"pack": await self._step(
            state["case_id"], "enrichment", "enrichment", "enrichment.completed", compute)}

    async def investigate(self, state: State) -> State:
        async def compute():
            async with self.db() as s:
                case = await s.get(Case, uuid.UUID(state["case_id"]))
                user = await model_stages.investigator_input(s, case, state["bundle"], state["pack"])
            out, usage = await model_stages.investigate(self.investigator, user)
            return Step(out, user, out["cited_evidence_ids"], usage)

        return {"investigation": await self._step(
            state["case_id"], "investigator", "investigator", "investigation.completed", compute)}

    async def review(self, state: State) -> State:
        async def compute():
            async with self.db() as s:
                case = await s.get(Case, uuid.UUID(state["case_id"]))
                user = await model_stages.skeptic_input(
                    s, case, state["bundle"], state["pack"], state["investigation"])
            out, usage = await model_stages.review(self.skeptic, user)
            return Step(out, user, usage=usage)

        return {"review": await self._step(state["case_id"], "skeptic", "skeptic", "skeptic.completed", compute)}

    async def policy(self, state: State) -> State:
        bundle, pack = state["bundle"], state["pack"]
        investigation, review = state["investigation"], state["review"]

        async def compute():
            async with self.db() as s:
                case = await s.get(Case, uuid.UUID(state["case_id"]))
                prior_escalation = case.prior_escalation
            inputs = {
                "severity": bundle["severity"], "family": bundle["family"],
                "telemetry_gaps": bundle["telemetry_gaps"],
                # .get: a stage recorded before this version has no assessment, which the gate refuses
                "content_assessment": bundle.get("content", {}).get("assessment", UNKNOWN),
                "evidence": [{"verdict": r["verdict"], "indicator_type": r["indicator_type"]} for r in pack["records"]],
                "critical_degraded": pack["critical_degraded"],
                "investigator": {k: investigation[k] for k in ("verdict", "confidence", "valid")},
                "skeptic": {k: review.get(k) for k in ("verdict", "injection_assessment", "valid")},
                "prior_escalation": prior_escalation,
            }
            decision = evaluate(inputs, min_confidence=self.min_confidence)
            actions = [] if decision["auto_close"] else containment.draft(bundle, pack, investigation)
            output = {**decision, "policy_version": POLICY_VERSION, "inputs": inputs,
                      "min_confidence": self.min_confidence, "containment": actions}
            return Step(output, inputs)

        def apply(session, case: Case, decision: dict) -> None:
            case.status = "CLOSED_BENIGN" if decision["auto_close"] else "AWAITING_APPROVAL"
            case.verdict = investigation["verdict"]
            case.risk_score = review["adjusted_risk_score"] if review["valid"] else None
            case.degraded = pack["critical_degraded"] or not (investigation["valid"] and review["valid"])
            case.investigation = {
                "bundle": bundle, "evidence": pack["records"], "degraded_sources": pack["degraded_sources"],
                "investigator": investigation, "skeptic": review, "policy": decision,
                "containment": decision["containment"],
            }
            case.lease_until, case.last_error = None, None
            if not decision["auto_close"]:
                session.add(ApprovalRequest(case_id=case.id, state="PENDING"))

        return {"decision": await self._step(
            state["case_id"], "policy", "policy_gate", "policy.decided", compute, apply)}

    def graph(self) -> StateGraph:
        builder = StateGraph(State)
        nodes = [("triage", self.triage), ("enrichment", self.enrichment), ("investigate", self.investigate),
                 ("skeptic", self.review), ("policy", self.policy)]
        for name, fn in nodes:
            builder.add_node(name, fn)
        order = [START, *(name for name, _ in nodes), END]
        for source, target in zip(order, order[1:]):
            builder.add_edge(source, target)
        return builder
