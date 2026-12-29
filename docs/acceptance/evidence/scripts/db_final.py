"""Compare databases and roles with the record taken before setup; count what the runtime role could connect to."""
import re
from pathlib import Path

from db_common import REPO, query

snapshot = re.search(r"\\set snapshot '(.*)'\n", (REPO.parent / "release-tools/setup_local_postgres.sql").read_text())[1]
now = {"|".join("" if v is None else str(v) for v in row) for row in query(snapshot.replace("''", "'"))}
before = set((REPO.parent / "release-tools/db-setup/before.txt").read_text().splitlines())
mine = lambda line: line.split("|")[1].startswith("sentinel")
print("present before setup:", len(before), "| all unchanged:", before <= now)
print("added since:", sorted(line.split("|")[0] + " " + line.split("|")[1] for line in now - before))
print("anything added that is not SentinelLedger's:", [l for l in now - before if not mine(l)])
others = query("SELECT count(*) FILTER (WHERE has_database_privilege('sentinel_app', oid, 'CONNECT')), count(*) "
               "FROM pg_database WHERE datallowconn AND datname NOT LIKE 'sentinel%%'")[0]
print(f"other databases the runtime role may open under PostgreSQL's defaults: {others[0]} of {others[1]} (never opened)")
print("open application sessions:", query("SELECT count(*) FROM pg_stat_activity WHERE usename LIKE 'sentinel%%' "
                                          "AND pid <> pg_backend_pid()")[0][0])
