"""One fresh alert -> approval -> verification -> replay run for the release, as the restricted database role.

    python release_run.py <repository>

Production mode: the local Qwen model and live NVD and CISA KEV; nothing is simulated or injected.
The API runs straight from the repository's working tree. Tokens are generated here and never printed.
"""
import json
import os
import secrets
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import psycopg

A = Path(__file__).resolve().parents[1]
REPO = Path(sys.argv[1]).resolve()
PY = str(A / "src/.venv/Scripts/python.exe")
DB = "release_r1"
PW = {"pg_super": (A / "pg_super.pw").read_text().strip(),
      "owner": secrets.token_hex(24), "app": secrets.token_hex(24)}
TOKENS = {role: secrets.token_hex(24) for role in ("admin", "analyst", "viewer", "ingest")}
results, processes = [], []


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{stamp()}  {'PASS' if ok else 'FAIL'}  {name}  :: {str(detail)[:400]}", flush=True)


def note(name, detail):
    print(f"{stamp()}  INFO  {name}  :: {str(detail)[:900]}", flush=True)


def call(method, path, role, body=None):
    request = urllib.request.Request("http://127.0.0.1:8000" + path, method=method,
                                     data=None if body is None else json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json",
                                              "Authorization": f"Bearer {TOKENS[role]}"})
    try:
        with urllib.request.urlopen(request, timeout=30) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def dsn(user, database=DB):
    key = {"postgres": "pg_super", "release_app": "app", "release_owner": "owner"}[user]
    return f"host=127.0.0.1 port=55433 dbname={database} user={user} password={PW[key]}"


def query(sql, user="postgres", database=DB):
    with psycopg.connect(dsn(user, database), autocommit=True) as db:
        cur = db.execute(sql)
        return cur.fetchall() if cur.description else []


def start(name, args, cwd, env):
    log = open(A / "logs" / f"52-{name}.log", "w", encoding="utf-8")
    process = subprocess.Popen(args, cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT,
                               stdin=subprocess.DEVNULL,
                               creationflags=subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW)
    processes.append((name, process))
    note(f"started {name}", f"pid {process.pid}")


def wait_for(url, seconds=90):
    end = time.time() + seconds
    while time.time() < end:
        try:
            with urllib.request.urlopen(url, timeout=3) as r:
                return r.status
        except OSError:
            time.sleep(1)
    raise TimeoutError(url)


def main():
    git = lambda *a: subprocess.run(["git", "-C", str(REPO), *a], capture_output=True, text=True).stdout.strip()
    note("source", f"HEAD {git('rev-parse', '--short', 'HEAD')}, "
                   f"{len(git('status', '--porcelain', '--', 'backend', 'frontend').splitlines())} changed or new "
                   "files under backend/ and frontend/")

    for statement in (f"DROP DATABASE IF EXISTS {DB} WITH (FORCE)", "DROP ROLE IF EXISTS release_app",
                      "DROP ROLE IF EXISTS release_owner",
                      f"CREATE ROLE release_owner LOGIN CREATEROLE NOSUPERUSER PASSWORD '<throwaway>'owner']}'",
                      f"CREATE DATABASE {DB} OWNER release_owner"):
        query(statement, database="postgres")
    for attempt in (1, 2):
        provision = subprocess.run(
            [PY, str(REPO / "deploy/provision_db.py")], capture_output=True, text=True, cwd=REPO,
            env={**os.environ, "OWNER_DATABASE_URL": f"postgresql://release_owner:{PW['owner']}@127.0.0.1:55433/{DB}",
                 "APP_DB_PASSWORD": PW["app"], "APP_DB_ROLE": "release_app"})
        check(f"provision_db.py as a non-superuser owner, run {attempt}", provision.returncode == 0,
              provision.stdout.splitlines()[:1] + provision.stderr.splitlines()[-1:])

    env = {**os.environ,
           "APP_ENV": "production", "PORT": "8000",
           "DATABASE_URL": f"postgresql+asyncpg://release_app:{PW['app']}@127.0.0.1:55433/{DB}",
           "SENTINEL_API_TOKENS": ",".join(f"release-{r}:{r}:{t}" for r, t in TOKENS.items()),
           "PROVIDER_MODE": "live", "ENABLE_NVD": "true", "ENABLE_CISA_KEV": "true",
           "ABUSEIPDB_API_KEY": "", "VULNCHECK_API_TOKEN": "", "VIRUSTOTAL_API_KEY": "", "NVD_API_KEY": "",
           "ANTHROPIC_API_KEY": "", "LLM_API_KEY": "", "LLM_PROVIDER": "openai_compatible", "SKEPTIC_PROVIDER": "",
           "LLM_BASE_URL": "http://127.0.0.1:11434/v1", "INVESTIGATOR_MODEL": "qwen2.5:7b-instruct",
           "SKEPTIC_MODEL": "qwen2.5:7b-instruct", "LLM_TIMEOUT_SECONDS": "300", "AUTOCLOSE_PROFILES": ""}
    try:
        start("api", [PY, "-m", "app.serve"], REPO / "backend", env)
        start("web", ["cmd", "/c", "npm", "run", "start", "--", "-H", "127.0.0.1", "-p", "3000"],
              A / "release-web", {**os.environ, "API_URL": "http://127.0.0.1:8000"})
        check("API ready", wait_for("http://127.0.0.1:8000/readyz") == 200)
        check("dashboard ready", wait_for("http://127.0.0.1:3000/login") == 200)

        roles = query(f"SELECT DISTINCT usename FROM pg_stat_activity WHERE datname='{DB}' AND backend_type="
                      "'client backend' AND pid <> pg_backend_pid()")
        check("the API's database sessions use only the restricted role", roles == [("release_app",)], roles)
        attributes = query("SELECT rolsuper, rolcreatedb, rolcreaterole, rolbypassrls FROM pg_roles "
                           "WHERE rolname='release_app'")
        check("that role is not superuser and cannot create databases or roles", attributes == [(False,) * 4],
              attributes)

        items = json.loads((REPO / "eval/demo_alerts.json").read_text(encoding="utf-8"))
        item = next(i for i in items if i["id"] == "BM-12")
        started = time.time()
        status, sent = call("POST", "/api/v1/ingest", "ingest", {"source": item["source"], "alert": item["alert"]})
        check("BM-12 accepted by the public ingest API", status == 202, f"HTTP {status} case {sent.get('case_id')}")
        case_id = sent["case_id"]
        while True:
            case = call("GET", f"/api/v1/cases/{case_id}", "viewer")[1]
            if case["status"] not in ("QUEUED", "INVESTIGATING"):
                break
            if time.time() - started > 900:
                raise TimeoutError("investigation")
            time.sleep(2)
        check("investigation finished and waits for an analyst", case["status"] == "AWAITING_APPROVAL",
              f"{case['status']} after {time.time() - started:.0f}s")
        inv = case["investigation"]
        for role in ("investigator", "skeptic"):
            answer = inv[role]
            check(f"{role}: real model, usable answer", answer["valid"] and "qwen" in str(answer.get("model")),
                  {k: answer.get(k) for k in ("model", "verdict", "confidence", "injection_assessment")})
        for e in inv["evidence"]:
            note("evidence", {k: e.get(k) for k in ("provider", "verdict", "simulated", "degraded_reason")}
                 | {"observation": e["observation"][:110]})
        kev = [e for e in inv["evidence"] if e["provider"] in ("cisa_kev", "nvd")]
        check("live NVD and CISA KEV evidence, not simulated or degraded",
              len(kev) == 2 and not any(e["simulated"] or e["degraded_reason"] for e in kev),
              [e["provider"] for e in kev])
        note("policy checks failed", [c["id"] for c in inv["policy"]["checks"] if not c["passed"]])

        check("a viewer cannot approve", call("POST", f"/api/v1/cases/{case_id}/approve", "viewer",
              {"decision": "approve_containment", "reason": "should be refused"})[0] == 403)

        browser = subprocess.run(["node", str(A / "scripts/release_ui.js"), case_id], capture_output=True, text=True,
                                 encoding="utf-8", timeout=300,
                                 env={**os.environ, "RELEASE_ANALYST_TOKEN": TOKENS["analyst"]})
        for line in (browser.stdout + browser.stderr).splitlines():
            note("browser", line)
        check("browser: sign in, approve, verify, replay", browser.returncode == 0, f"exit {browser.returncode}")

        case = call("GET", f"/api/v1/cases/{case_id}", "viewer")[1]
        check("case is CONTAINMENT_APPROVED and matches its ledger",
              case["status"] == "CONTAINMENT_APPROVED" and case["record_mismatches"] == [],
              (case["status"], case["record_mismatches"]))
        code, verify = call("GET", f"/api/v1/cases/{case_id}/verify-chain", "viewer")
        check("verify-chain: valid and records match", code == 200 and verify["valid"] and verify["records_match"],
              {k: verify.get(k) for k in ("valid", "records_match", "verified_entries", "mismatches")})
        code, replay = call("GET", f"/api/v1/cases/{case_id}/replay", "viewer")
        check("replay: same policy decision, no provider or model called",
              code == 200 and replay["policy_recheck"]["matches"] is True and not replay["called_model"]
              and not replay["fetched_new_intelligence"], replay.get("policy_recheck"))
        code, refused = call("POST", f"/api/v1/cases/{case_id}/approve", "analyst",
                             {"decision": "override_benign", "reason": "A second decision on the same case."})
        check("a second decision is refused", code == 409, f"HTTP {code} {refused}")
        note("ledger", [f"{r[0]}:{r[1]}/{r[2]}" for r in query(
            f"SELECT sequence_number, agent_name, action_type FROM ledger_entries WHERE case_id='{case_id}' ORDER BY 1")])
        runs = query(f"SELECT node, status, latency_ms FROM agent_execution_runs WHERE case_id='{case_id}' "
                     "ORDER BY started_at")
        note("stage runs", runs)

        for statement in (f"UPDATE ledger_entries SET action_type='x' WHERE case_id='{case_id}'",
                          f"DELETE FROM ledger_entries WHERE case_id='{case_id}'",
                          "ALTER TABLE ledger_entries DISABLE TRIGGER ALL"):
            try:
                query(statement, user="release_app")
                check(f"restricted role refused: {statement.split()[0]}", False, "statement ran")
            except psycopg.Error as error:
                check(f"restricted role refused: {statement.split()[0]}", True, str(error).splitlines()[0])

        audit = subprocess.run([str(A / "devvenv/Scripts/python.exe"), str(A / "scripts/db_audit.py"), dsn("postgres")],
                               capture_output=True, text=True, encoding="utf-8")
        for line in audit.stdout.splitlines():
            note("db_audit", line)
        check("independent database audit ran", audit.returncode == 0, audit.stderr.splitlines()[-1:])
    finally:
        for name, process in reversed(processes):
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True)
            note(f"stopped {name}", f"pid {process.pid}")
    print(f"\n{sum(results)} pass, {len(results) - sum(results)} fail")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
