"""The repository's browser suite against a clean clone, demo mode, restricted database role.

    python e2e_run.py <clean clone>
"""
import os
import subprocess
import sys

import release_run as r

DB = "e2e_r1"


def main():
    for statement in (f"DROP DATABASE IF EXISTS {DB} WITH (FORCE)", "DROP ROLE IF EXISTS release_app",
                      "DROP ROLE IF EXISTS release_owner",
                      f"CREATE ROLE release_owner LOGIN CREATEROLE NOSUPERUSER PASSWORD '<throwaway>'owner']}'",
                      f"CREATE DATABASE {DB} OWNER release_owner"):
        if statement.startswith("DROP ROLE IF EXISTS release_app"):
            r.query("DROP DATABASE IF EXISTS release_r1 WITH (FORCE)", database="postgres")
        r.query(statement, database="postgres")
    subprocess.run([r.PY, str(r.REPO / "deploy/provision_db.py")], check=True, capture_output=True, cwd=r.REPO,
                   env={**os.environ, "APP_DB_PASSWORD": r.PW["app"], "APP_DB_ROLE": "release_app",
                        "OWNER_DATABASE_URL": f"postgresql://release_owner:{r.PW['owner']}@127.0.0.1:55433/{DB}"})
    subprocess.run([r.PY, str(r.REPO / "scripts/make_env.py"), "--demo"], check=True, capture_output=True, cwd=r.REPO)
    settings = dict(line.split("=", 1) for line in (r.REPO / ".env").read_text(encoding="utf-8").splitlines()
                    if "=" in line and not line.startswith("#"))
    env = {**os.environ, **settings, "PORT": "8000",
           "DATABASE_URL": f"postgresql+asyncpg://release_app:{r.PW['app']}@127.0.0.1:55433/{DB}"}
    tokens = {p.split(":")[1]: p.split(":")[2].strip() for p in settings["SENTINEL_API_TOKENS"].split(",")}
    try:
        r.start("e2e-api", [r.PY, "-m", "app.serve"], r.REPO / "backend", env)
        r.start("e2e-web", ["cmd", "/c", "npm", "run", "start", "--", "-H", "127.0.0.1", "-p", "3000"],
                r.A / "release-web", {**os.environ, "API_URL": "http://127.0.0.1:8000"})
        r.wait_for("http://127.0.0.1:8000/readyz")
        r.wait_for("http://127.0.0.1:3000/login")
        run = subprocess.run(["cmd", "/c", "npx", "playwright", "test"], cwd=r.A / "release-web",
                             capture_output=True, text=True, encoding="utf-8", timeout=600,
                             env={**os.environ, "E2E_CHANNEL": "msedge",
                                  "E2E_OUTPUT": str(r.A / "pw-results"),
                                  **{f"E2E_{role.upper()}_TOKEN": tokens[role] for role in ("admin", "analyst", "viewer")}})
        print(run.stdout + run.stderr)
        return run.returncode
    finally:
        for name, process in reversed(r.processes):
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True)
            r.note(f"stopped {name}", f"pid {process.pid}")


sys.exit(main())
