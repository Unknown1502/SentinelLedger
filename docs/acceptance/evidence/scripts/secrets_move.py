"""Move the local database settings out of the synced folder and replace the passwords. Prints no secrets."""
import os
import secrets
import subprocess
import sys
from pathlib import Path

import psycopg
from psycopg import sql
from sqlalchemy.engine import make_url

OLD = Path("<workspace>/sentinelledger/.env.local")
FOLDER = Path(os.environ["LOCALAPPDATA"]) / "SentinelLedger"
NEW = FOLDER / "local.env"


def connect(url, password=None):
    u = make_url(url)
    return psycopg.connect(host=u.host, port=u.port, dbname=u.database, user=u.username,
                           password=password or u.password, autocommit=True, connect_timeout=10)


def main():
    if NEW.exists():
        sys.exit(f"{NEW} already exists; nothing done")
    old = dict(line.split("=", 1) for line in OLD.read_text(encoding="utf-8").splitlines()
               if "=" in line and not line.startswith("#"))
    FOLDER.mkdir(exist_ok=True)
    account = f"{os.environ['USERDOMAIN']}\\{os.environ['USERNAME']}"
    subprocess.run(["icacls", str(FOLDER), "/inheritance:r", "/grant:r", f"{account}:(OI)(CI)F"],
                   check=True, capture_output=True)

    values, fresh = dict(old), {}
    for key in ("OWNER_DATABASE_URL", "TEST_DATABASE_URL"):
        fresh[key] = secrets.token_hex(24)
        values[key] = make_url(old[key]).set(password=fresh[key]).render_as_string(hide_password=False)
    values["APP_DB_PASSWORD"] = secrets.token_hex(24)  # the role does not exist yet; provisioning sets it
    values["DATABASE_URL"] = make_url(old["DATABASE_URL"]).set(
        password=values["APP_DB_PASSWORD"]).render_as_string(hide_password=False)
    values["SENTINEL_API_TOKENS"] = ",".join(
        f"local-{role}:{role}:{secrets.token_hex(24)}" for role in ("ingest", "viewer", "analyst", "admin"))
    lines = ["# Local SentinelLedger settings. Holds passwords and tokens: never commit or share this file."]
    lines += [f"{k}={v}" for k, v in values.items()]
    NEW.write_bytes(("\n".join(lines) + "\n").encode())

    for key, password in fresh.items():
        with connect(old[key]) as db:
            user = make_url(old[key]).username
            # The server receives only the SCRAM verifier, never the password.
            verifier = db.pgconn.encrypt_password(password.encode(), user.encode(), b"scram-sha-256").decode()
            db.execute(sql.SQL("ALTER ROLE {} PASSWORD {}").format(sql.Identifier(user), sql.Literal(verifier)))
        with connect(values[key]) as db:
            print(f"{user}: new password works ->", db.execute("SELECT current_user").fetchone()[0])
        try:
            connect(old[key]).close()
            sys.exit(f"{user}: the old password still works")
        except psycopg.OperationalError:
            print(f"{user}: old password refused")
    OLD.unlink()
    print(f"moved to {NEW}; {OLD.name} removed from the project folder")


main()
