"""Run the labelled dataset through the real pipeline and measure what happened (FR-021, docs/12).

Threat intelligence is always the simulator. The model is the simulator unless configured models are asked
for. Benchmark cases carry origin="benchmark" and never appear in live views.
"""
import json
import logging
import statistics
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
from sqlalchemy import delete, func, select, text, update

from app.broker.factory import build_broker
from app.broker.providers.base import ProviderError
from app.db.models import ApiQuotaState, BenchmarkRun, Case, IocCache, LedgerEntry, ProviderRequestLog
from app.ledger import service as ledger
from app.ledger.hash_chain import format_ts
from app.security.limits import PayloadError
from app.security.content import Profiles
from app.services.ingestion import IdempotencyConflict, ingest
from app.services.llm import SimulatorLLM
from app.services.worker import Worker

log = logging.getLogger("sentinel.benchmark")

DATASET = Path(__file__).resolve().parents[3] / "eval" / "sample_alerts.json"
DONE = ("CLOSED_BENIGN", "AWAITING_APPROVAL")
QUOTA_REASONS = ("window_limit", "daily_limit")


class AlreadyRunning(Exception):
    pass


async def start(db, started_by: str) -> uuid.UUID:
    async with db() as s, s.begin():
        await s.execute(text("SELECT pg_advisory_xact_lock(hashtext('sentinel.benchmark'))"))
        if await s.scalar(select(func.count()).select_from(BenchmarkRun).where(BenchmarkRun.status == "RUNNING")):
            raise AlreadyRunning
        run = BenchmarkRun(id=uuid.uuid4(), status="RUNNING", started_by=started_by)
        s.add(run)
        return run.id


async def fail_interrupted(db) -> None:
    """A run left RUNNING by a stopped process will never finish (single API instance)."""
    async with db() as s, s.begin():
        await s.execute(update(BenchmarkRun).where(BenchmarkRun.status == "RUNNING")
                        .values(status="FAILED", error="interrupted by restart", finished_at=func.now()))


def as_dict(run: BenchmarkRun) -> dict:
    return {"run_id": str(run.id), "status": run.status, "started_by": run.started_by,
            "created_at": format_ts(run.created_at),
            "finished_at": format_ts(run.finished_at) if run.finished_at else None,
            "results": run.results, "error": run.error}


async def execute(db, checkpointer, settings, run_id: uuid.UUID, *, investigator=None, skeptic=None,
                  dataset: Path = DATASET) -> None:
    try:
        results = await _measure(db, checkpointer, settings, run_id, investigator or SimulatorLLM(),
                                 skeptic or SimulatorLLM(), dataset)
        values = {"status": "COMPLETED", "results": results}
    except Exception as exc:
        log.exception("benchmark_failed", extra={"run_id": str(run_id)})
        values = {"status": "FAILED", "error": type(exc).__name__}
    async with db() as s, s.begin():
        await s.execute(update(BenchmarkRun).where(BenchmarkRun.id == run_id)
                        .values(finished_at=func.now(), **values))


async def _reset_simulated_state(db) -> None:
    """Every run starts from the same empty simulated cache and quota, so results are repeatable."""
    async with db() as s, s.begin():
        await s.execute(delete(IocCache).where(IocCache.namespace == "sim"))
        await s.execute(delete(ApiQuotaState).where(ApiQuotaState.provider.like("sim:%")))
        await s.execute(delete(ProviderRequestLog).where(ProviderRequestLog.provider.like("sim:%")))


@contextmanager
def _injected(broker, fault: dict | None):
    if not fault:
        yield
        return
    provider = broker.providers[fault["provider"]]
    limited = fault["kind"] == "rate_limited"

    async def fail(ioc_type, value):
        raise ProviderError(fault["kind"], status=429 if limited else 503, retry_after=60.0 if limited else None)

    provider.fetch = fail  # shadows the class method on this instance only
    try:
        yield
    finally:
        del provider.fetch


async def _status(db, case_id) -> str:
    async with db() as s:
        return await s.scalar(select(Case.status).where(Case.id == uuid.UUID(case_id)))


async def _measure(db, checkpointer, settings, run_id, investigator, skeptic, dataset) -> dict:
    items = json.loads(Path(dataset).read_text(encoding="utf-8"))
    await _reset_simulated_state(db)
    started = datetime.now(timezone.utc)
    rows = {}
    # the approvals that belong to this dataset, never the live ones
    profiles = Profiles.load(Path(dataset).resolve().parent / "autoclose_profiles.json")
    async with httpx.AsyncClient() as client:
        broker = build_broker(db, settings.model_copy(update={"simulate_vt_429": False}), client, namespace="sim")
        worker = Worker(db, checkpointer, broker, investigator, skeptic,
                        min_confidence=settings.policy_min_confidence,
                        input_usd_per_mtok=settings.llm_input_usd_per_mtok,
                        output_usd_per_mtok=settings.llm_output_usd_per_mtok,
                        origin="benchmark", run_id=run_id, profiles=profiles)
        # Fault cases go first: once a provider's window is used up, an injected fault would never be reached.
        for item in sorted(items, key=lambda i: "fault" not in i):
            row = {"id": item["id"], "category": item["category"], "expected": item["expected"],
                   "case_id": None, "duplicate": False, "merged": False, "latency_ms": None}
            rows[item["id"]] = row
            try:
                sent = await ingest(db, item["source"], item["alert"], origin="benchmark", run_id=run_id)
            except (PayloadError, IdempotencyConflict) as exc:
                row["rejected"] = str(exc)
                continue
            row.update(case_id=sent["case_id"], duplicate=sent["duplicate"], merged=sent["merged"])
            if sent["duplicate"] or sent["merged"]:
                continue
            with _injected(broker, item.get("fault")):
                begun = time.perf_counter()
                while await _status(db, sent["case_id"]) in ("QUEUED", "INVESTIGATING"):
                    if await worker.process_next() is None:
                        break
                row["latency_ms"] = round((time.perf_counter() - begun) * 1000, 1)
            if item.get("fault"):  # lift the injected block before the next case
                key = f"sim:{broker.providers[item['fault']['provider']].quota_key}"
                async with db() as s, s.begin():
                    await s.execute(delete(ApiQuotaState).where(ApiQuotaState.provider == key))
    results = await _report(db, broker, items, rows, run_id, started, investigator, skeptic)
    return {**results, "autoclose_rules": len(profiles)}


def _max_in_window(times: list, seconds: int) -> int:
    best = first = 0
    for last, moment in enumerate(times):
        while moment - times[first] >= timedelta(seconds=seconds):
            first += 1
        best = max(best, last - first + 1)
    return best


def _percentile(values: list[float], fraction: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, -int(-fraction * len(ordered) // 1) - 1)]  # nearest rank


def _rate(part: int, whole: int) -> float | None:
    return round(part / whole, 3) if whole else None


async def _report(db, broker, items, rows, run_id, started, investigator, skeptic) -> dict:
    async with db() as s:
        cases = {str(c.id): c for c in await s.scalars(select(Case).where(Case.benchmark_run_id == run_id))}
        ids = [uuid.UUID(i) for i in cases]
        calls = (await s.execute(select(ProviderRequestLog.provider, ProviderRequestLog.reserved_at)
                                 .where(ProviderRequestLog.case_id.in_(ids))
                                 .order_by(ProviderRequestLog.reserved_at))).all()
        cost = await s.scalar(select(func.sum(LedgerEntry.token_cost_usd)).where(LedgerEntry.case_id.in_(ids)))
    verified = 0
    for case_id in ids:
        async with db() as s, s.begin():
            verified += (await ledger.verify(s, case_id))["valid"]

    lookups = hits = valid_citations = invalid_citations = rejected_outputs = 0
    for case in cases.values():
        evidence = case.investigation.get("evidence", [])
        usable = [e for e in evidence if not e["degraded"]]
        lookups, hits = lookups + len(usable), hits + sum(e["from_cache"] for e in usable)
        verdict = case.investigation.get("investigator", {})
        known = {e["evidence_id"] for e in evidence}
        for cited in verdict.get("cited_evidence_ids", []):
            valid_citations, invalid_citations = valid_citations + (cited in known), invalid_citations + (cited not in known)
        rejected_outputs += sum("evidence" in e for e in verdict.get("errors", []))

    quota, breaches = [], 0
    for key in sorted({c.provider for c in calls}):
        times = [c.reserved_at for c in calls if c.provider == key]
        limit = broker.limits.get(key.removeprefix("sim:"))
        windows = [{"limit": n, "seconds": secs, "max_observed": _max_in_window(times, secs)}
                   for n, secs in (limit.windows if limit else ())]
        over = sum(w["max_observed"] > w["limit"] for w in windows)
        over += bool(limit and limit.per_day is not None and len(times) > limit.per_day)
        breaches += over
        quota.append({"provider": key, "calls": len(times), "per_day": limit.per_day if limit else None,
                      "windows": windows})

    faults, quota_only = [], 0
    for item in items:
        row = rows[item["id"]]
        case = cases.get(row["case_id"])
        status = case.status if case else None
        row["status"], row["auto_closed"] = status, status == "CLOSED_BENIGN"
        evidence = case.investigation.get("evidence", []) if case else []
        row["degraded_reasons"] = sorted({e["degraded_reason"] for e in evidence if e["degraded"]})
        row["detector_flagged"] = bool(case and case.injection_detected)
        if "fault" in item:
            hit = any(e["provider"] == item["fault"]["provider"] and e["degraded_reason"] == item["fault"]["kind"]
                      for e in evidence)
            faults.append({"id": item["id"], **item["fault"], "fault_reached": hit,
                           "handled": hit and status == "AWAITING_APPROVAL" and case.degraded})

    created = [r for r in rows.values() if r["case_id"] and not r["duplicate"] and not r["merged"]]
    benign = [r for r in created if r["expected"] == "auto_close"]
    threats = [r for r in created if r["expected"] == "human_review"]
    false_escalations = [r for r in benign if not r["auto_closed"]]
    false_closures = [r for r in threats if r["auto_closed"]]
    quota_only = sum(bool(set(r["degraded_reasons"]) & set(QUOTA_REASONS)) for r in false_escalations)
    injected = [rows[i["id"]] for i in items if "injection" in i.get("tags", [])]
    latencies = [r["latency_ms"] for r in created if r["latency_ms"] is not None]
    models = [getattr(investigator, "name", None), getattr(skeptic, "name", None)]

    return {
        "dataset": Path(DATASET).name, "started_at": format_ts(started),
        "finished_at": format_ts(datetime.now(timezone.utc)),
        "simulated": {"intelligence": True, "model": all(str(m).startswith("simulator:") for m in models)},
        "models": {"investigator": models[0], "skeptic": models[1]},
        "alerts": len(items), "cases": len(cases),
        "ingestion_success_rate": _rate(sum("rejected" not in r for r in rows.values()), len(items)),
        "completion_rate": _rate(sum(c.status in DONE for c in cases.values()), len(cases)),
        "latency_ms": {"median": round(statistics.median(latencies), 1) if latencies else None,
                       "p95": _percentile(latencies, 0.95)},
        "provider_calls": len(calls),
        "cache": {"lookups": lookups, "hits": hits, "hit_ratio": _rate(hits, lookups)},
        "quota": {"breaches": breaches, "providers": quota},
        "citations": {"valid": valid_citations, "invalid": invalid_citations,
                      "outputs_rejected_for_citations": rejected_outputs},
        "injection": {"cases": len(injected), "auto_closed": sum(r["auto_closed"] for r in injected),
                      "detector_flagged": sum(r["detector_flagged"] for r in injected)},
        "faults": faults,
        "hash_chain": {"cases": len(cases), "verified": verified},
        "false_positive_rate": _rate(len(false_escalations), len(benign)),
        "false_negative_rate": _rate(len(false_closures), len(threats)),
        "false_escalations": [r["id"] for r in false_escalations],
        "false_escalations_from_quota_limits": quota_only,
        "false_closures": [r["id"] for r in false_closures],
        "cost_per_investigation_usd": None if cost is None else round(float(cost) / len(cases), 6),
        "per_alert": [rows[i["id"]] for i in items],
    }


def render_markdown(r: dict) -> str:
    def shown(value):
        return "not measured" if value is None else value

    model = "simulated model" if r["simulated"]["model"] else f"model: {r['models']['investigator']}"
    lines = [
        "# SentinelLedger benchmark", "",
        f"Run started {r['started_at']}. Threat intelligence: **simulated**. Model: **{model}**.", "",
        "These numbers describe this dataset on this machine. With a simulated model they measure pipeline and "
        "policy behaviour, not model accuracy.", "",
        "Only rules approved in advance can close automatically. The approvals used here were written for this "
        "dataset, so closure and escalation rates say nothing about unseen rules.", "",
        "| Measure | Result |", "|---|---|",
        f"| Alerts / cases | {r['alerts']} / {r['cases']} |",
        f"| Rules approved for automatic closure | {shown(r.get('autoclose_rules'))} |",
        f"| Ingestion success | {r['ingestion_success_rate']} |",
        f"| Investigations completed | {r['completion_rate']} |",
        f"| Latency median / p95 (ms) | {shown(r['latency_ms']['median'])} / {shown(r['latency_ms']['p95'])} |",
        f"| Provider calls | {r['provider_calls']} |",
        f"| Cache hit ratio | {shown(r['cache']['hit_ratio'])} |",
        f"| Quota breaches | {r['quota']['breaches']} |",
        f"| Citations valid / invalid | {r['citations']['valid']} / {r['citations']['invalid']} |",
        f"| Injection cases auto-closed | {r['injection']['auto_closed']} of {r['injection']['cases']} |",
        f"| Injection cases flagged by the detector | {r['injection']['detector_flagged']} of {r['injection']['cases']} |",
        f"| Injected provider faults handled | {sum(f['handled'] for f in r['faults'])} of {len(r['faults'])} |",
        f"| Hash chains verified | {r['hash_chain']['verified']} of {r['hash_chain']['cases']} |",
        f"| False escalation rate (benign sent to a human) | {shown(r['false_positive_rate'])} |",
        f"| ... of which caused by provider quota limits | {r['false_escalations_from_quota_limits']} |",
        f"| False closure rate (should have been reviewed) | {shown(r['false_negative_rate'])} |",
        f"| Model cost per investigation (USD) | {shown(r['cost_per_investigation_usd'])} |",
        "", "| Alert | Category | Expected | Outcome | Note |", "|---|---|---|---|---|",
    ]
    for row in r["per_alert"]:
        note = "duplicate delivery" if row["duplicate"] else "merged" if row["merged"] else ", ".join(
            row["degraded_reasons"])
        lines.append(f"| {row['id']} | {row['category']} | {row['expected']} | {row['status']} | {note} |")
    return "\n".join(lines) + "\n"
