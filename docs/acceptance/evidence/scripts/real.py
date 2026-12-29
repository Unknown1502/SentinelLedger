"""Configuration C: real local model, live NVD and CISA KEV. Nothing injected."""
import json, sys, time
from common import A, call, note, check, save, send, settle, sql
DB = "sentinel_real"
items = {i["id"]: i for f in ("demo_alerts.json", "sample_alerts.json") for i in json.loads((A / "src/eval" / f).read_text(encoding="utf-8"))}
out = []
for key in sys.argv[1:]:
    item = items[key]
    started = time.time()
    case = settle(send(item["alert"], item["source"])[1]["case_id"], timeout=900)
    seconds = time.time() - started
    inv, sk = case["investigation"]["investigator"], case["investigation"]["skeptic"]
    ev = [{"provider": e["provider"], "verdict": e["verdict"], "degraded": e["degraded_reason"], "simulated": e["simulated"], "observation": e["observation"][:90]} for e in case["investigation"]["evidence"]]
    failed = [c["id"] for c in case["investigation"]["policy"]["checks"] if not c["passed"]]
    valid = call("GET", f"/api/v1/cases/{case['id']}/verify-chain")[1]["valid"]
    record = {"id": key, "case": case["id"], "seconds": round(seconds, 1), "status": case["status"], "failed_checks": failed, "chain_valid": valid,
              "investigator": {k: inv[k] for k in ("verdict", "confidence", "valid", "rationale", "cited_evidence_ids", "recommended_next_action", "model")},
              "skeptic": {k: sk.get(k) for k in ("verdict", "injection_assessment", "valid", "rationale")}, "evidence": ev}
    out.append(record)
    print(json.dumps(record, indent=1), flush=True)
    check(f"real run {key}: finished, chain valid, both model answers usable", valid and inv["valid"] and sk.get("valid"), f"{case['status']} in {seconds:.0f}s")
runs = sql(DB, "select node, round(avg(latency_ms))::int, max(latency_ms), round(avg(input_tokens))::int, round(avg(output_tokens))::int from agent_execution_runs where node in ('investigator','skeptic') group by 1")
note("model latency ms (avg, max) and tokens (in, out)", runs)
(A / "logs" / f"23-real-{'-'.join(sys.argv[1:])}.json").write_text(json.dumps(out, indent=1))
save("23-real-checks")
