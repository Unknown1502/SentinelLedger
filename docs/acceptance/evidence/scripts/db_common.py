"""Settings from %LOCALAPPDATA%/SentinelLedger/local.env and connections to the local server. No secrets printed."""
import os
from pathlib import Path

import psycopg
from sqlalchemy.engine import make_url

A = Path(__file__).resolve().parents[1]
REPO = Path("<workspace>/sentinelledger")
SETTINGS = Path(os.environ["LOCALAPPDATA"]) / "SentinelLedger" / "local.env"
ENV = dict(line.split("=", 1) for line in SETTINGS.read_text(encoding="utf-8").splitlines()
           if "=" in line and not line.startswith("#"))
URLS = {"owner": ENV["OWNER_DATABASE_URL"], "app": ENV["DATABASE_URL"], "test": ENV["TEST_DATABASE_URL"]}
TOKENS = {entry.split(":")[1]: entry.split(":")[2] for entry in ENV["SENTINEL_API_TOKENS"].split(",")}


def dsn(who, database=None):
    u = make_url(URLS[who])
    return f"host={u.host} port={u.port} dbname={database or u.database} user={u.username} password={u.password}"


def query(sql, who="owner", database=None, params=None):
    with psycopg.connect(dsn(who, database), autocommit=True, connect_timeout=10) as db:
        cur = db.execute(sql, params)
        return cur.fetchall() if cur.description else []


def refused(statement, who="app", database=None):
    """Run a statement in a transaction that is always rolled back; report whether the server refused it."""
    with psycopg.connect(dsn(who, database), connect_timeout=10) as db:
        try:
            db.execute(statement)
            return False, "statement ran (rolled back)"
        except psycopg.Error as error:
            return True, str(error).splitlines()[0]
        finally:
            db.rollback()
