"""Add the database acceptance evidence to the repository, sanitised. Adds files; removes and overwrites nothing."""
import shutil
import sys

import release_collect_rules as rules
from db_common import A, REPO

OUT = REPO / "docs/acceptance/evidence"
TOOLS = REPO.parent / "release-tools"
FILES = [(A / "logs" / n, "logs") for n in (
    "db-run.log", "db-api.log", "db-web.log", "db-suite.log", "db-live.log", "db-browser.log", "db-browser-api.log",
    "db-schema.log", "db-inspect.log", "db-server.log", "db-before-tests.txt")]
FILES += [(A / "db-shots" / n, "shots") for n in ("1-case.png", "2-approved.png", "3-verified.png")]
FILES += [(A / "scripts" / n, "scripts") for n in (
    "db_common.py", "db_stack.py", "db_run.py", "db_ui.js", "db_browser.py", "db_schema.py",
    "db_inspect.py", "db_snapshot.py", "db_final.py", "db_secret_scan.py", "secrets_move.py", "db_collect.py", "release_collect_rules.py")]
FILES += [(TOOLS / n, "scripts") for n in ("setup_local_postgres.ps1", "setup_local_postgres.sql")]

targets = []
for source, folder in FILES:
    name = source.name if source.name.startswith(("db", "secrets", "setup", "release")) else f"db-{source.name}"
    target = OUT / folder / name
    if target.exists():
        sys.exit(f"{target.name} already exists; nothing overwritten")
    targets.append((source, target))
for source, target in targets:
    target.parent.mkdir(parents=True, exist_ok=True)
    if source.suffix == ".png":
        shutil.copyfile(source, target)
        continue
    text = source.read_bytes().decode("utf-8-sig", "replace")
    for pattern, replacement in rules.SUBSTITUTIONS:
        text = pattern.sub(replacement, text)
    target.write_text(text, encoding="utf-8", newline="\n")
print("added", len(targets), "files")
