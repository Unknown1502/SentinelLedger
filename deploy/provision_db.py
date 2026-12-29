"""Migrate a hosted database as its owner and create the restricted role the running service uses.

    OWNER_DATABASE_URL=postgresql://... APP_DB_PASSWORD=... python deploy/provision_db.py [--wipe-all-data]

Run this from your own machine, so the owner's password is never given to the service. The service then
gets DATABASE_URL with the role below. That role cannot create or drop anything, cannot change or delete
ledger entries, and cannot switch off the triggers. Safe to run again after a new migration.

--wipe-all-data drops the whole `public` schema first. It is how a demonstration is put back to its
starting state, and it destroys every case and ledger in that database.

The owner does not have to be a superuser: it needs CREATEROLE and to own the database. An existing role
that holds more rights than the service needs is refused, not adjusted.
"""
import argparse
import asyncio
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from sqlalchemy import text  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402
from sqlalchemy.exc import DBAPIError  # noqa: E402

from app.db.session import make_engine  # noqa: E402

DEFAULT_ROLE = "sentinel_app"
# Rows the service removes: the lookup cache, quota state, request logs and finished workflow checkpoints.
MAY_DELETE = ("ioc_cache", "api_quota_state", "provider_request_logs",
              "checkpoints", "checkpoint_blobs", "checkpoint_writes")
NEVER_UPDATE = ("ledger_entries", "alembic_version", "checkpoint_migrations")
NEVER_INSERT = ("alembic_version", "checkpoint_migrations")


def normalise(url: str) -> str:
    """Hosts hand out postgres:// or postgresql://; the application uses the asyncpg driver."""
    return re.sub(r"^postgres(ql)?://", "postgresql+asyncpg://", url)


def check(role: str, password: str) -> None:
    """Both are written into SQL and into a URL, so only plain characters are accepted."""
    if not re.fullmatch(r"[a-z_][a-z0-9_]{0,62}", role):
        raise SystemExit("APP_DB_ROLE must be lower-case letters, digits and underscores")
    if not re.fullmatch(r"[A-Za-z0-9]{24,}", password):
        raise SystemExit("APP_DB_PASSWORD must be at least 24 letters and digits")


async def grant(owner_url: str, role: str, password: str) -> None:
    check(role, password)
    engine = make_engine(normalise(owner_url))
    try:
        async with engine.begin() as conn:
            unsafe = await conn.scalar(text(
                "SELECT r.rolsuper OR r.rolcreatedb OR r.rolcreaterole OR r.rolreplication OR r.rolbypassrls "
                "OR r.rolname = current_user OR EXISTS "
                "(SELECT 1 FROM pg_tables t WHERE t.tableowner = r.rolname) "
                "FROM pg_roles r WHERE r.rolname = :role"), {"role": role})
            if unsafe:
                raise SystemExit(f"refusing to use '{role}': it is the owner, owns tables, or is a superuser "
                                 "or holds CREATEDB, CREATEROLE, REPLICATION or BYPASSRLS")
            # Only a superuser may name those attributes when altering a role, even to switch them off.
            # A new role does not get them unless asked, and an existing one that has them was refused above.
            verb = "ALTER" if unsafe is not None else "CREATE"
            await conn.execute(text(f"{verb} ROLE {role} LOGIN PASSWORD '{password}'"))
            database = await conn.scalar(text("SELECT quote_ident(current_database())"))
            tables = (await conn.scalars(text(
                "SELECT tablename FROM pg_tables WHERE schemaname = 'public'"))).all()
            statements = [
                "REVOKE CREATE ON SCHEMA public FROM PUBLIC",
                f"GRANT CONNECT ON DATABASE {database} TO {role}",
                f"GRANT USAGE ON SCHEMA public TO {role}",
                f"REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {role}",
                f"GRANT SELECT ON ALL TABLES IN SCHEMA public TO {role}",
                f"GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {role}",
            ]
            for table in tables:
                writes = [w for w, denied in (("INSERT", NEVER_INSERT), ("UPDATE", NEVER_UPDATE))
                          if table not in denied]
                if table in MAY_DELETE:
                    writes.append("DELETE")
                if writes:
                    statements.append(f'GRANT {", ".join(writes)} ON "{table}" TO {role}')
            for statement in statements:
                await conn.execute(text(statement))
    except DBAPIError as error:
        # SQLAlchemy's message quotes the statement, and one statement carries the password.
        raise SystemExit(f"provisioning failed: {error.orig}") from None
    finally:
        await engine.dispose()


async def wipe(owner_url: str) -> None:
    engine = make_engine(normalise(owner_url))
    try:
        async with engine.begin() as conn:
            await conn.execute(text("DROP SCHEMA public CASCADE"))
            await conn.execute(text("CREATE SCHEMA public"))
    finally:
        await engine.dispose()


def run(coroutine) -> None:
    factory = asyncio.SelectorEventLoop if sys.platform == "win32" else None
    with asyncio.Runner(loop_factory=factory) as runner:
        runner.run(coroutine)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--wipe-all-data", action="store_true")
    args = parser.parse_args()
    owner = os.environ.get("OWNER_DATABASE_URL", "")
    password = os.environ.get("APP_DB_PASSWORD", "")
    role = os.environ.get("APP_DB_ROLE", DEFAULT_ROLE)
    if not owner:
        raise SystemExit("OWNER_DATABASE_URL is not set")
    check(role, password)
    owner = normalise(owner)

    from app.db.migrate import migrate

    if args.wipe_all_data:
        run(wipe(owner))
        print("wiped the public schema")
    migrate(owner)
    run(grant(owner, role, password))
    host = make_url(owner)
    print(f"database is at head; role '{role}' is ready")
    print(f"give the service: DATABASE_URL=postgresql+asyncpg://{role}:<APP_DB_PASSWORD>"
          f"@<database host>:<port>/{host.database}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
