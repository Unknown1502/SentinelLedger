"""The labelled benchmark through the real pipeline, with simulated intelligence and model."""
import asyncio
import json
from pathlib import Path

from sqlalchemy import select

from app.db.models import Case
from app.services.benchmark import DATASET, render_markdown

API = "/api/v1"


def test_dataset_is_labelled_and_large_enough():
    items = json.loads(Path(DATASET).read_text(encoding="utf-8"))
    assert len(items) >= 25 and len({i["id"] for i in items}) == len(items)
    assert {i["expected"] for i in items} == {"auto_close", "human_review"}
    categories = {i["category"] for i in items}
    assert {"cron", "backup", "ssh_bruteforce", "suspicious_ip", "known_malicious", "cve_kev", "duplicate",
            "missing_telemetry", "api_failure", "prompt_injection", "forced_429", "ambiguous"} <= categories


async def wait_for_run(api, run_id) -> dict:
    for _ in range(600):
        run = (await api.get(f"{API}/benchmark/{run_id}", headers=api.auth("viewer"))).json()
        if run["status"] != "RUNNING":
            return run
        await asyncio.sleep(0.1)
    raise AssertionError("benchmark did not finish")


async def test_run_reports_measured_results_and_stays_out_of_live_views(api, db):
    started = await api.post(f"{API}/benchmark/run", json={}, headers=api.auth("admin"))
    assert started.status_code == 202
    busy = await api.post(f"{API}/benchmark/run", json={}, headers=api.auth("admin"))
    assert busy.status_code == 409

    run = await wait_for_run(api, started.json()["run_id"])
    assert run["status"] == "COMPLETED", run["error"]
    r = run["results"]
    items = json.loads(Path(DATASET).read_text(encoding="utf-8"))
    assert r["alerts"] == len(items) and r["ingestion_success_rate"] == 1.0 and r["completion_rate"] == 1.0
    assert r["simulated"] == {"intelligence": True, "model": True}
    assert r["hash_chain"]["verified"] == r["hash_chain"]["cases"] == r["cases"]
    assert r["quota"]["breaches"] == 0 and r["provider_calls"] > 0
    assert r["citations"]["invalid"] == 0 and r["cost_per_investigation_usd"] is None
    assert r["latency_ms"]["p95"] >= r["latency_ms"]["median"] > 0
    assert all(f["handled"] for f in r["faults"]) and {f["kind"] for f in r["faults"]} == {"rate_limited", "server"}
    by_id = {c["id"]: c for c in r["per_alert"]}
    assert by_id["BM-16"]["duplicate"] and by_id["BM-17"]["merged"]
    assert not by_id["BM-07"]["auto_closed"] and not by_id["BM-14"]["auto_closed"]
    assert r["false_negative_rate"] is not None and r["false_positive_rate"] is not None
    assert r["injection"]["cases"] == 5
    assert "simulated" in render_markdown(r).lower()
    # which rules may close decides the numbers, so the report has to say how many there were
    assert r["autoclose_rules"] == 14 and "Rules approved for automatic closure | 14" in render_markdown(r)

    live = (await api.get(f"{API}/cases", headers=api.auth("viewer"))).json()
    assert live["total"] == 0
    assert (await api.get(f"{API}/approvals", headers=api.auth("viewer"))).json()["items"] == []
    runs = (await api.get(f"{API}/benchmark", headers=api.auth("viewer"))).json()["items"]
    assert [x["run_id"] for x in runs] == [started.json()["run_id"]]
    async with db() as s:
        assert set((await s.scalars(select(Case.origin))).all()) == {"benchmark"}


async def test_benchmark_is_admin_only(api):
    for role in ("viewer", "analyst", "ingest"):
        response = await api.post(f"{API}/benchmark/run", json={}, headers=api.auth(role))
        assert response.status_code == 403
    assert (await api.get(f"{API}/benchmark/00000000-0000-0000-0000-000000000000",
                          headers=api.auth("viewer"))).status_code == 404


async def test_benchmark_is_disabled_in_production(api_factory):
    async with api_factory(app_env="production", provider_mode="live", llm_provider="none") as api:
        response = await api.post(f"{API}/benchmark/run", json={}, headers=api.auth("admin"))
        assert response.status_code == 403


async def test_a_deployment_can_switch_benchmark_runs_off(api_factory):
    """A shared demonstration must not let a run clear the cache, quota and request log behind other cases."""
    async with api_factory(benchmark_enabled=False) as api:
        refused = await api.post(f"{API}/benchmark/run", json={}, headers=api.auth("admin"))
        assert refused.status_code == 403 and "disabled on this deployment" in refused.json()["error"]["message"]
        assert (await api.get(f"{API}/benchmark", headers=api.auth("viewer"))).json()["items"] == []
