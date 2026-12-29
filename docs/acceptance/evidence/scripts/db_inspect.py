"""Read-only: server, roles, database privileges and migration state of the local SentinelLedger databases."""
import psycopg

from db_common import dsn, query

print("server:", query("SELECT version()")[0][0])
for name in ("port", "data_directory", "listen_addresses", "password_encryption", "log_statement"):
    try:
        print(f"  {name} = {query(f'SHOW {name}')[0][0]}")
    except psycopg.Error as error:
        print(f"  {name}: not visible to this role")
print("roles (super, createdb, createrole, replication, bypassrls, login):")
for row in query("SELECT rolname, rolsuper, rolcreatedb, rolcreaterole, rolreplication, rolbypassrls, rolcanlogin "
                 "FROM pg_roles WHERE rolname LIKE 'sentinel%' ORDER BY 1"):
    print("  ", row[0], ["yes" if v else "no" for v in row[1:]])
print("memberships (member of role, admin, inherit, set):",
      query("SELECT m.rolname, r.rolname, a.admin_option, a.inherit_option, a.set_option FROM pg_auth_members a "
            "JOIN pg_roles r ON r.oid=a.roleid JOIN pg_roles m ON m.oid=a.member WHERE r.rolname LIKE 'sentinel%' "
            "OR m.rolname LIKE 'sentinel%' ORDER BY 1,2"))
print("databases (owner, acl):",
      query("SELECT datname, pg_get_userbyid(datdba), coalesce(datacl::text,'default') FROM pg_database "
            "WHERE datname LIKE 'sentinel%' ORDER BY 1"))
print("parameter grants:", query("SELECT parname, paracl::text FROM pg_parameter_acl"))
print("public schema owner/acl:", query("SELECT pg_get_userbyid(nspowner), nspacl::text FROM pg_namespace "
                                        "WHERE nspname='public'"))
tables = [r[0] for r in query("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY 1")]
print(f"tables in sentinelledger: {len(tables)} {tables}")
if "alembic_version" in tables:
    print("alembic revision:", query("SELECT version_num FROM alembic_version"))
try:
    psycopg.connect(dsn("test", "sentinelledger"), connect_timeout=10).close()
    print("test role connecting to sentinelledger: ALLOWED")
except psycopg.OperationalError as error:
    print("test role connecting to sentinelledger: refused -", str(error).split("FATAL:")[-1].strip().splitlines()[0])
