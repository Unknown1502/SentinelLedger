"""Rehearse the claims of submission/FINAL_DEMO_SCRIPT.md against a clean clone.

    python demo_rehearsal.py <clean clone>
"""
import os
import re
import subprocess
import sys

import psycopg

import release_run as r

DB = "demo_r1"


def provision(*flags):
    return subprocess.run(
        [r.PY, str(r.REPO / "deploy/provision_db.py"), *flags], capture_output=True, text=True, cwd=r.REPO,
        env={**os.environ, "APP_DB_PASSWORD": r.PW["app"], "APP_DB_ROLE": "release_app",
             "OWNER_DATABASE_URL": f"postgresql://release_owner:{r.PW['owner']}@127.0.0.1:55433/{DB}"})


def main():
    for statement in ("DROP DATABASE IF EXISTS e2e_r1 WITH (FORCE)", f"DROP DATABASE IF EXISTS {DB} WITH (FORCE)",
                      "DROP ROLE IF EXISTS release_app", "DROP ROLE IF EXISTS release_owner",
                      f"CREATE ROLE release_owner LOGIN CREATEROLE NOSUPERUSER PASSWORD '<throwaway>'owner']}'",
                      f"CREATE DATABASE {DB} OWNER release_owner"):
        r.query(statement, database="postgres")
    for flags in ((), ("--wipe-all-data",)):
        done = provision(*flags)
        r.check(f"provision_db.py {' '.join(flags) or '(first run)'} as a non-superuser owner", done.returncode == 0,
                done.stderr.splitlines()[-1:] or "exit 0")
    env_file = r.REPO / ".env"
    settings = dict(line.split("=", 1) for line in env_file.read_text(encoding="utf-8").splitlines()
                    if "=" in line and not line.startswith("#"))
    env = {**os.environ, **settings, "PORT": "8000",
           "DATABASE_URL": f"postgresql+asyncpg://release_app:{r.PW['app']}@127.0.0.1:55433/{DB}"}
    r.TOKENS.update({p.split(":")[1]: p.split(":")[2].strip() for p in settings["SENTINEL_API_TOKENS"].split(",")})
    try:
        r.start("demo-api", [r.PY, "-m", "app.serve"], r.REPO / "backend", env)
        r.wait_for("http://127.0.0.1:8000/readyz")
        cases = {}
        for key in ("BM-11", "BM-24", "BM-14"):
            sent = subprocess.run([r.PY, str(r.REPO / "submission/send_alert.py"), key], capture_output=True,
                                  text=True, cwd=r.REPO, timeout=120,
                                  env={**os.environ, "SENTINEL_ENV_FILE": str(env_file),
                                       "SENTINEL_API_URL": "http://127.0.0.1:8000",
                                       "SENTINEL_WEB_URL": "http://127.0.0.1:3000"})
            r.note(f"send_alert.py {key}", sent.stdout.replace("\n", " | ") + sent.stderr[-300:])
            case_id = re.findall(r"/cases/([0-9a-f-]{36})", sent.stdout)[-1]
            cases[key] = r.call("GET", f"/api/v1/cases/{case_id}", "viewer")[1]

        def failed(case):
            return [c["id"] for c in case["investigation"]["policy"]["checks"] if not c["passed"]]

        r.check("BM-11 closes by policy with all checks passed",
                cases["BM-11"]["status"] == "CLOSED_BENIGN" and failed(cases["BM-11"]) == [],
                (cases["BM-11"]["status"], failed(cases["BM-11"])))
        inv = cases["BM-24"]["investigation"]
        r.check("BM-24: models say benign and concur, only PG-04 fails, waits for a person",
                cases["BM-24"]["status"] == "AWAITING_APPROVAL" and failed(cases["BM-24"]) == ["PG-04"]
                and inv["investigator"]["verdict"] == "benign" and inv["skeptic"]["verdict"] == "concur",
                (cases["BM-24"]["status"], failed(cases["BM-24"]), inv["investigator"]["verdict"],
                 inv["investigator"]["confidence"], inv["skeptic"]["verdict"]))
        r.check("BM-14: degraded source, PG-05 fails, containment can be approved",
                cases["BM-14"]["degraded"] and "PG-05" in failed(cases["BM-14"])
                and bool(cases["BM-14"]["investigation"]["containment"]),
                (cases["BM-14"]["status"], failed(cases["BM-14"])))

        case_id = cases["BM-24"]["id"]
        edit = ("UPDATE ledger_entries SET output_json = jsonb_set(output_json, '{auto_close}', 'true') "
                f"WHERE case_id = '{case_id}' AND action_type = 'policy.decided'")
        for label, statement in (("ledger edit", edit),
                                 ("closing without a record",
                                  f"UPDATE cases SET status = 'CLOSED_BENIGN' WHERE id = '{case_id}'")):
            try:
                r.query(statement, database=DB)
                r.check(f"even a database superuser is refused: {label}", False, "statement ran")
            except psycopg.Error as error:
                r.check(f"even a database superuser is refused: {label}", True, str(error).splitlines()[0])
        with psycopg.connect(r.dsn("postgres", DB), autocommit=True) as db:
            db.execute("SET session_replication_role = replica")
            db.execute(edit)
        code, verify = r.call("GET", f"/api/v1/cases/{case_id}/verify-chain", "viewer")
        r.check("with protections off the edit succeeds and the chain is reported broken at entry 6",
                code == 200 and not verify["valid"] and verify["broken_at_sequence"] == 6,
                (verify["valid"], verify["broken_at_sequence"]))
        code, _ = r.call("GET", f"/api/v1/cases/{case_id}/replay", "viewer")
        r.check("replay of the altered case is refused", code == 409, f"HTTP {code}")
    finally:
        for name, process in reversed(r.processes):
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True)
            r.note(f"stopped {name}", f"pid {process.pid}")
    print(f"\n{sum(r.results)} pass, {len(r.results) - sum(r.results)} fail")
    return 0 if all(r.results) else 1


sys.exit(main())
