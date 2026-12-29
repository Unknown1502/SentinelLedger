"""Do any of the current local passwords or tokens appear in the logs, the reports or the repository? Prints no secrets."""
import subprocess
from pathlib import Path

from sqlalchemy.engine import make_url

from db_common import A, ENV, REPO, TOKENS

secrets_ = [ENV["APP_DB_PASSWORD"], make_url(ENV["OWNER_DATABASE_URL"]).password,
            make_url(ENV["TEST_DATABASE_URL"]).password, *TOKENS.values()]
assert len(secrets_) == 7 and all(len(s) >= 40 for s in secrets_)
tracked = subprocess.run(["git", "-C", str(REPO), "ls-files", "--cached", "--others", "--exclude-standard"],
                         capture_output=True, text=True, encoding="utf-8").stdout.splitlines()
places = {"logs": [p for p in (A / "logs").glob("db-*")], "repository": [REPO / f for f in tracked],
          "release-tools": [p for p in (REPO.parent / "release-tools").rglob("*") if p.is_file()]}
for name, files in places.items():
    hits = [p.name for p in files if p.is_file() and any(s.encode() in p.read_bytes() for s in secrets_)]
    print(f"{name}: {len(files)} files, {len(hits)} containing a password or token {hits}")
