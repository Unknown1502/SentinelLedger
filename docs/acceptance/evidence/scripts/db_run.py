"""Database acceptance: real workflow, restart, crash recovery and connection loss on the local PostgreSQL 17.

Production mode, restricted role, local Qwen model, live NVD and CISA KEV. Nothing is simulated or injected.
The alerts are the synthetic ones in eval/demo_alerts.json. No secrets are printed.
"""
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

import db_stack as stack
from db_common import A, ENV, REPO, TOKENS, dsn, query, refused

results = []
ALERTS = {i["id"]: i for i in json.loads((REPO / "eval/demo_alerts.json").read_text(encoding="utf-8"))}
SETTINGS = {**stack.PRODUCTION, "DATABASE_URL": ENV["DATABASE_URL"],
            "SENTINEL_API_TOKENS": ENV["SENTINEL_API_TOKENS"]}


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{stack.stamp()}  {'PASS' if ok else 'FAIL'}  {name}  :: {str(detail)[:500]}", flush=True)


def note(name, detail):
    print(f"{stack.stamp()}  INFO  {name}  :: {str(detail)[:900]}", flush=True)


def call(method, path, role="viewer", body=None):
    request = urllib.request.Request("http://127.0.0.1:8000" + path, method=method,
                                     data=None if body is None else json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json",
                                              "Authorization": f"Bearer {TOKENS[role]}"})
    try:
        with urllib.request.urlopen(request, timeout=30) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def ingest(alert_id):
    item = ALERTS[alert_id]
    status, sent = call("POST", "/api/v1/ingest", "ingest", {"source": item["source"], "alert": item["alert"]})
    check(f"{alert_id} accepted by the ingest API", status == 202, f"HTTP {status} case {sent.get('case_id')}")
    return sent["case_id"]


def finished(case_id, seconds=900):
    started = time.time()
    while True:
        case = call("GET", f"/api/v1/cases/{case_id}")[1]
        if case["status"] not in ("QUEUED", "INVESTIGATING"):
            return case, time.time() - started
        if time.time() - started > seconds:
            raise TimeoutError(case_id)
        time.sleep(2)


def one(sql, *params):
    return query(sql, params=params)[0][0]


def sessions():
    return query("SELECT usename, count(*) FROM pg_stat_activity WHERE datname='sentinelledger' "
                 "AND pid <> pg_backend_pid() GROUP BY 1 ORDER BY 1")


def ledger_of(case_id):
    return query("SELECT sequence_number, agent_name, action_type, node_key, entry_hash FROM ledger_entries "
                 "WHERE case_id=%s ORDER BY 1", params=(case_id,))


def runs_of(case_id):
    return query("SELECT node, status, latency_ms FROM agent_execution_runs WHERE case_id=%s ORDER BY started_at",
                 params=(case_id,))


def checkpoints_of(case_id):
    return tuple(one(f"SELECT count(*) FROM {t} WHERE thread_id=%s", case_id)
                 for t in ("checkpoints", "checkpoint_writes", "checkpoint_blobs"))


def snapshot(case_id):
    """Everything stored about a finished case, plus the shared cache and quota rows."""
    return {
        "api": call("GET", f"/api/v1/cases/{case_id}")[1],
        "case": query("SELECT status, attempts, severity, indicators::text, investigation::text, updated_at "
                      "FROM cases WHERE id=%s", params=(case_id,)),
        "alerts": query("SELECT md5(raw_payload::text), md5(normalized::text) FROM alerts WHERE case_id=%s",
                        params=(case_id,)),
        "ledger": ledger_of(case_id),
        "runs": runs_of(case_id),
        "approvals": query("SELECT state, decision, decided_at FROM approval_requests WHERE case_id=%s",
                           params=(case_id,)),
        "feedback": query("SELECT label FROM analyst_feedback WHERE case_id=%s", params=(case_id,)),
        "checkpoints": checkpoints_of(case_id),
        "quota": query("SELECT provider, day, day_count FROM api_quota_state ORDER BY 1"),
        "cache": query("SELECT provider, ioc_hash, fetched_at, expires_at FROM ioc_cache ORDER BY 1,2"),
    }


def compare(before, after, label):
    changed = [k for k in before if before[k] != after[k]]
    check(label, not changed, f"compared {', '.join(before)}; changed: {changed or 'nothing'}")


def chain_ok(case_id, label):
    code, verify = call("GET", f"/api/v1/cases/{case_id}/verify-chain")
    check(f"{label}: chain valid and records match the ledger",
          code == 200 and verify["valid"] and verify["records_match"],
          {k: verify.get(k) for k in ("valid", "records_match", "verified_entries", "mismatches")})


def replay_ok(case_id, label):
    code, replay = call("GET", f"/api/v1/cases/{case_id}/replay")
    check(f"{label}: replay gives the same policy decision, calls no provider or model",
          code == 200 and replay["policy_recheck"]["matches"] is True and not replay["called_model"]
          and not replay["fetched_new_intelligence"], replay.get("policy_recheck"))


def workflow():
    case_id = ingest("BM-12")
    check("alert and case are in PostgreSQL",
          one("SELECT count(*) FROM alerts WHERE case_id=%s", case_id) == 1,
          query("SELECT status, severity, source FROM cases WHERE id=%s", params=(case_id,)))
    case, seconds = finished(case_id)
    check("background worker finished the investigation; it waits for an analyst",
          case["status"] == "AWAITING_APPROVAL", f"{case['status']} after {seconds:.0f}s")
    inv = case["investigation"]
    for role in ("investigator", "skeptic"):
        answer = inv[role]
        check(f"{role}: real model, answer passed validation", answer["valid"] and "qwen" in str(answer.get("model")),
              {k: answer.get(k) for k in ("model", "verdict", "confidence", "injection_assessment")})
    for e in inv["evidence"]:
        note("evidence", {k: e.get(k) for k in ("provider", "verdict", "simulated", "degraded_reason")}
             | {"observation": e["observation"][:110]})
    feeds = [e for e in inv["evidence"] if e["provider"] in ("cisa_kev", "nvd")]
    check("live NVD and CISA KEV evidence stored, not simulated or degraded",
          len(feeds) == 2 and not any(e["simulated"] or e["degraded_reason"] for e in feeds),
          [e["provider"] for e in feeds])
    check("policy gate ran and did not auto-close", inv["policy"]["auto_close"] is False,
          [c["id"] for c in inv["policy"]["checks"] if not c["passed"]])
    check("a viewer cannot approve", call("POST", f"/api/v1/cases/{case_id}/approve", "viewer",
          {"decision": "approve_containment", "reason": "should be refused"})[0] == 403)
    browser = subprocess.run(["node", str(A / "scripts/db_ui.js"), case_id], capture_output=True, text=True,
                             encoding="utf-8", timeout=300,
                             env={**os.environ, "RELEASE_ANALYST_TOKEN": TOKENS["analyst"]})
    for line in (browser.stdout + browser.stderr).splitlines():
        note("browser", line)
    check("browser: sign in, approve, verify, replay", browser.returncode == 0, f"exit {browser.returncode}")
    case = call("GET", f"/api/v1/cases/{case_id}")[1]
    check("case is CONTAINMENT_APPROVED and matches its ledger",
          case["status"] == "CONTAINMENT_APPROVED" and case["record_mismatches"] == [],
          (case["status"], case["record_mismatches"]))
    chain_ok(case_id, "first case")
    replay_ok(case_id, "first case")
    code, _ = call("POST", f"/api/v1/cases/{case_id}/approve", "analyst",
                   {"decision": "override_benign", "reason": "A second decision on the same case."})
    check("a second decision is refused", code == 409, f"HTTP {code}")
    note("ledger", [f"{r[0]}:{r[1]}/{r[2]}" for r in ledger_of(case_id)])
    note("stage runs", runs_of(case_id))
    check("approval and analyst feedback are stored",
          query("SELECT state, decision FROM approval_requests WHERE case_id=%s", params=(case_id,))
          == [("DECIDED", "approve_containment")]
          and one("SELECT label FROM analyst_feedback WHERE case_id=%s", case_id) == "confirmed_threat")
    check("cache, quota state, request log and checkpoints are stored",
          one("SELECT count(*) FROM ioc_cache") > 0 and one("SELECT count(*) FROM api_quota_state") > 0
          and one("SELECT count(*) FROM provider_request_logs") > 0 and checkpoints_of(case_id)[0] > 0,
          {"cache": query("SELECT provider, ioc_type FROM ioc_cache ORDER BY 1"),
           "quota": query("SELECT provider, day_count FROM api_quota_state ORDER BY 1"),
           "checkpoints/writes/blobs": checkpoints_of(case_id)})
    for statement in (f"UPDATE ledger_entries SET action_type='x' WHERE case_id='{case_id}'",
                      f"DELETE FROM ledger_entries WHERE case_id='{case_id}'",
                      "ALTER TABLE ledger_entries DISABLE TRIGGER ALL"):
        ok, message = refused(statement)
        check(f"restricted role refused on real rows: {statement.split()[0]}", ok, message)
    return case_id


def crash_and_recover(first):
    case_id = ingest("BM-07")
    end = time.time() + 300
    while not (runs_of(case_id) and checkpoints_of(case_id)[0] >= 3
               and one("SELECT status FROM cases WHERE id=%s", case_id) == "INVESTIGATING"):
        if time.time() > end:
            raise TimeoutError("second investigation did not get under way")
        time.sleep(0.5)
    time.sleep(3)
    before = snapshot(first)
    stack.stop("api")
    state = query("SELECT status, attempts, lease_until > now() FROM cases WHERE id=%s", params=(case_id,))
    partial_runs, partial_ledger = runs_of(case_id), ledger_of(case_id)
    saved = checkpoints_of(case_id)
    check("backend killed mid-investigation: the database still shows it in progress with its lease",
          state == [("INVESTIGATING", 1, True)], state)
    check("the partial work is in PostgreSQL", saved[0] > 0 and len(partial_runs) < 5,
          {"stages done": [r[0] for r in partial_runs], "ledger entries": len(partial_ledger),
           "checkpoints/writes/blobs": saved})

    stack.start_api(SETTINGS)
    check("backend and worker restarted; API ready", call("GET", "/readyz")[0] == 200)
    compare(before, snapshot(first), "first case is unchanged after the restart")
    case, seconds = finished(case_id)
    stages = [r[0] for r in runs_of(case_id)]
    entries = ledger_of(case_id)
    attempts = one("SELECT attempts FROM cases WHERE id=%s", case_id)
    check("the abandoned case was taken up again and finished", case["status"] == "AWAITING_APPROVAL"
          and attempts == 2, f"{case['status']}, attempt {attempts}, {seconds:.0f}s after restart")
    check("it resumed from the checkpoint: no stage ran or was recorded twice",
          len(stages) == len(set(stages)) == 5 and entries[:len(partial_ledger)] == partial_ledger
          and len({e[3] for e in entries}) == len(entries),
          {"stages": stages, "ledger": [e[2] for e in entries]})
    check("checkpoints kept and extended", checkpoints_of(case_id)[0] > saved[0],
          (saved, "->", checkpoints_of(case_id)))
    chain_ok(case_id, "recovered case")
    replay_ok(case_id, "recovered case")
    return case_id


def lose_connections(first):
    before = snapshot(first)
    dropped = query("SELECT count(*) FROM (SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE "
                    "datname='sentinelledger' AND usename='sentinel_app' AND pid <> pg_backend_pid()) t", who="app")[0][0]
    check("every database connection of the application was terminated", dropped >= 2, f"{dropped} connections")
    check("API still ready afterwards", call("GET", "/readyz")[0] == 200)
    compare(before, snapshot(first), "first case reads back unchanged over the new connections")
    case_id = ingest("BM-01")
    case, seconds = finished(case_id)
    attempts = one("SELECT attempts FROM cases WHERE id=%s", case_id)
    check("worker reconnected and processed a new alert at the first attempt",
          case["status"] == "AWAITING_APPROVAL" and attempts == 1, f"{case['status']}, attempt {attempts}, {seconds:.0f}s")
    chain_ok(case_id, "case after connection loss")
    return case_id


def main():
    try:
        stack.start_api(SETTINGS)
        stack.start_web()
        check("API ready", call("GET", "/readyz")[0] == 200, call("GET", "/readyz")[1])
        check("the API's database sessions use only the restricted role",
              [s[0] for s in sessions()] == ["sentinel_app"], sessions())
        first = workflow()
        second = crash_and_recover(first)
        third = lose_connections(first)

        before = {c: snapshot(c) for c in (first, second, third)}
        stack.stop_all()
        time.sleep(3)
        check("with everything stopped, no application sessions remain", sessions() == [], sessions())
        stack.start_api(SETTINGS)
        stack.start_web()
        for case_id, label in zip(before, ("first", "recovered", "third")):
            compare(before[case_id], snapshot(case_id), f"{label} case unchanged after a full restart")
            chain_ok(case_id, f"{label} case after the full restart")
        check("still only the restricted role", [s[0] for s in sessions()] == ["sentinel_app"], sessions())

        audit = subprocess.run([sys.executable, str(A / "scripts/db_audit.py"), dsn("owner")],
                               capture_output=True, text=True, encoding="utf-8")
        for line in audit.stdout.splitlines():
            note("db_audit", line)
        check("independent read-only recomputation of every chain",
              audit.returncode == 0 and "chains_failing_independent_recomputation: []" in audit.stdout
              and "evidence_refs_unresolved: []" in audit.stdout, audit.stderr.splitlines()[-1:])
    finally:
        stack.stop_all()
    print(f"\n{sum(results)} pass, {len(results) - sum(results)} fail")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
