"""Names of every database and role, and row counts of the main database."""
from db_common import query
print("databases", [r[0] for r in query("SELECT datname FROM pg_database ORDER BY 1") if r[0].startswith(("sentinel", "prov_"))],
      "total", query("SELECT count(*) FROM pg_database")[0][0])
print("roles", [r[0] for r in query("SELECT rolname FROM pg_roles WHERE rolname !~ '^pg_' ORDER BY 1") if r[0].startswith(("sentinel", "owner_", "app_"))],
      "total", query("SELECT count(*) FROM pg_roles WHERE rolname !~ '^pg_'")[0][0])
tables = [r[0] for r in query("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY 1")]
print("main database rows", {t: query(f'SELECT count(*) FROM "{t}"')[0][0] for t in tables})
