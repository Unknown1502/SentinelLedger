"""The repository's browser suite in demo mode, on the TEST database, with a temporary restricted role."""
import os
import secrets
import subprocess

from sqlalchemy.engine import make_url

import db_stack as stack
from db_common import A, ENV, REPO, query

ROLE = "sentinel_app_test"
owner = ENV["TEST_DATABASE_URL"]
assert make_url(owner).database == "sentinelledger_test"  # --wipe-all-data below must never see another database
password = secrets.token_hex(24)
tokens = {role: secrets.token_hex(24) for role in ("admin", "analyst", "viewer", "ingest")}

provision = subprocess.run(
    [stack.API_PY, str(REPO / "deploy/provision_db.py"), "--wipe-all-data"], cwd=REPO, capture_output=True, text=True,
    env={**os.environ, "OWNER_DATABASE_URL": owner, "APP_DB_PASSWORD": password, "APP_DB_ROLE": ROLE})
print(provision.stdout.strip().splitlines()[:2], provision.returncode, provision.stderr[-300:])
assert provision.returncode == 0
demo = {**stack.PRODUCTION, "APP_ENV": "demo", "PROVIDER_MODE": "sim", "LLM_PROVIDER": "simulator",
        "SIMULATE_VT_429": "true", "AUTOCLOSE_PROFILES": "eval/autoclose_profiles.json",
        "SENTINEL_API_TOKENS": ",".join(f"e2e-{r}:{r}:{t}" for r, t in tokens.items()),
        "DATABASE_URL": make_url(owner).set(username=ROLE, password=password).render_as_string(hide_password=False)}
try:
    stack.start_api(demo, "browser-api")
    stack.start_web()
    print("sessions on the test database:",
          query("SELECT usename, count(*) FROM pg_stat_activity WHERE datname='sentinelledger_test' "
                "AND pid<>pg_backend_pid() GROUP BY 1", who="test"))
    run = subprocess.run(
        ["cmd", "/c", "npx", "playwright", "test"], cwd=A / "release-web", capture_output=True, text=True,
        encoding="utf-8", timeout=600,
        env={**os.environ, "E2E_CHANNEL": "msedge", "E2E_OUTPUT": str(A / "db-pw-results"),
             **{f"E2E_{r.upper()}_TOKEN": tokens[r] for r in ("admin", "analyst", "viewer")}})
    print(run.stdout + run.stderr)
    print("playwright exit", run.returncode)
finally:
    stack.stop_all()
    query(f"DROP OWNED BY {ROLE}", who="test")
    query(f"DROP ROLE {ROLE}", who="test")
    print("temporary role removed:",
          query("SELECT count(*) FROM pg_roles WHERE rolname=%s", params=(ROLE,))[0][0] == 0)
raise SystemExit(run.returncode)
