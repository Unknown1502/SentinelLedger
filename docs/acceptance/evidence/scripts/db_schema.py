"""Compare the live schema with the models, and test what the runtime role can and cannot do."""
import sys
from pathlib import Path

from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex, CreateTable

sys.path.insert(0, str(Path("<workspace>/sentinelledger/backend")))
from app.db.models import Base  # noqa: E402

from db_common import query, refused  # noqa: E402

results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name}  :: {str(detail)[:600]}")


dialect = postgresql.dialect()
prepare = dialect.identifier_preparer
constraints, indexes = set(), set()
for table in Base.metadata.sorted_tables:
    constraints |= {prepare.format_constraint(c).strip('"') for c in table.constraints if c.name is not None}
    indexes |= {str(CreateIndex(i).compile(dialect=dialect)).split(" INDEX ")[1].split()[0] for i in table.indexes}
    CreateTable(table).compile(dialect=dialect)

live_constraints = {r[0] for r in query("SELECT conname FROM pg_constraint c JOIN pg_namespace n ON n.oid=connamespace "
                                        "WHERE nspname='public' AND contype IN ('p','f','u','c')")}
live_indexes = {r[0] for r in query("SELECT indexname FROM pg_indexes WHERE schemaname='public'")}
kinds = query("SELECT contype::text, count(*) FROM pg_constraint c JOIN pg_namespace n ON n.oid=connamespace "
              "WHERE nspname='public' AND conrelid::regclass::text NOT LIKE 'checkpoint%' GROUP BY 1 ORDER BY 1")
check(f"all {len(constraints)} named constraints in the models exist", constraints <= live_constraints,
      f"missing {sorted(constraints - live_constraints)}; by type {dict(kinds)}")
check(f"all {len(indexes)} indexes in the models exist", indexes <= live_indexes, sorted(indexes - live_indexes))
partial = query("SELECT indexname, indexdef FROM pg_indexes WHERE schemaname='public' AND indexdef LIKE '% WHERE %'")
check("the two partial unique indexes keep their conditions", len(partial) == 2,
      [(name, definition.split(" WHERE ")[1]) for name, definition in partial])
triggers = query("SELECT tgname, tgrelid::regclass::text, tgenabled::text FROM pg_trigger "
                 "WHERE NOT tgisinternal ORDER BY 1")
check("append-only and closure triggers exist and are enabled",
      [t[0] for t in triggers] == ["cases_closure_needs_record", "ledger_entries_no_change",
                                   "ledger_entries_no_truncate"] and all(t[2] == "O" for t in triggers), triggers)
tables = sorted(r[0] for r in query("SELECT tablename FROM pg_tables WHERE schemaname='public'"))
checkpoints = [t for t in tables if t.startswith("checkpoint")]
check("LangGraph checkpoint tables exist",
      checkpoints == ["checkpoint_blobs", "checkpoint_migrations", "checkpoint_writes", "checkpoints"],
      (checkpoints, "migration rows", query("SELECT count(*) FROM checkpoint_migrations")[0][0]))
check("every model table exists", {t.name for t in Base.metadata.sorted_tables} <= set(tables), tables)

print("\nruntime role")
attributes = query("SELECT rolsuper, rolcreatedb, rolcreaterole, rolreplication, rolbypassrls FROM pg_roles "
                   "WHERE rolname='sentinel_app'")[0]
check("not superuser, no CREATEDB, CREATEROLE, REPLICATION or BYPASSRLS", not any(attributes), attributes)
check("owns no table, schema, function or database",
      query("SELECT (SELECT count(*) FROM pg_class WHERE relowner='sentinel_app'::regrole) "
            "+ (SELECT count(*) FROM pg_namespace WHERE nspowner='sentinel_app'::regrole) "
            "+ (SELECT count(*) FROM pg_proc WHERE proowner='sentinel_app'::regrole) "
            "+ (SELECT count(*) FROM pg_database WHERE datdba='sentinel_app'::regrole)")[0][0] == 0)
check("member of no other role",
      query("SELECT count(*) FROM pg_auth_members WHERE member='sentinel_app'::regrole")[0][0] == 0)
print("  table privileges (select, insert, update, delete, truncate):")
for table in tables:
    row = query("SELECT " + ", ".join(f"has_table_privilege('sentinel_app', %(t)s, '{p}')"
                                      for p in ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE")),
                params={"t": f"public.{table}"})[0]
    print(f"    {table:24s} {' '.join('y' if v else '-' for v in row)}")
for statement in ("UPDATE ledger_entries SET agent_name='x'", "DELETE FROM ledger_entries",
                  "TRUNCATE ledger_entries", "ALTER TABLE ledger_entries DISABLE TRIGGER ALL",
                  "DROP TRIGGER cases_closure_needs_record ON cases", "SET session_replication_role = replica",
                  "CREATE TABLE intruder (id int)", "UPDATE alembic_version SET version_num='0000'",
                  "DELETE FROM cases", "CREATE ROLE intruder"):
    ok, message = refused(statement)
    check(f"refused: {statement}", ok, message)

print(f"\n{sum(results)} pass, {len(results) - sum(results)} fail")
raise SystemExit(0 if all(results) else 1)
