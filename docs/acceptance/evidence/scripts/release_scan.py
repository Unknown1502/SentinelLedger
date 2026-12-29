"""Secret and privacy scan before committing or publishing. Prints file names and kinds, never the values.

    python release_scan.py files <repo>      every file git would commit or has committed (working tree)
    python release_scan.py objects <repo>    every blob, commit and tag in the object database
"""
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

A = Path(__file__).resolve().parents[1]
ROOT = Path(sys.argv[2]).resolve()


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True).stdout


def real_secrets():
    """Every credential actually used on this machine for this project's runs."""
    found = {(A / f"{n}.pw").read_text().strip() for n in ("pg_super", "owner", "app")}
    for env in A.glob("**/.env"):
        if "node_modules" in env.parts:
            continue
        for line in env.read_text(encoding="utf-8", errors="replace").splitlines():
            key, _, value = line.partition("=")
            if key == "SENTINEL_API_TOKENS":
                found |= {p.split(":", 2)[2].strip() for p in value.split(",") if p.count(":") >= 2}
            elif re.search(r"PASSWORD|API_KEY|API_TOKEN", key) and len(value.strip()) >= 8:
                found.add(value.strip())
    return {s for s in found if s}


SOURCE = ROOT.parent / "sentinelledger"
private_emails = {e for e in git(SOURCE, "log", "--all", "--format=%ae%n%ce").decode().split()
                  if not e.endswith("@users.noreply.github.com")}
configured = subprocess.run(["git", "-C", str(SOURCE), "config", "user.email"], capture_output=True, text=True)
if configured.stdout.strip():
    private_emails.add(configured.stdout.strip())
literal = {"real credential": real_secrets(), "private email": private_emails, "account folder name": {Path.home().name}}
patterns = {
    "key-like string": rb"\b(?:sk-[A-Za-z0-9_-]{20,}|sk-ant-[A-Za-z0-9_-]{10,}|ghp_[A-Za-z0-9]{30,}|github_pat_\w{40,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{35}|xox[baprs]-[A-Za-z0-9-]{10,})\b",
    "private key": rb"BEGIN [A-Z ]*PRIVATE KEY",
    "personal mail address": rb"[\w.+-]+@(?:gmail|outlook|yahoo|hotmail|proton|icloud)\.\w+",
    "local path": rb"(?i)(?:[A-Z]:|/c)[\\/]{1,2}Users[\\/]{1,2}[^\\/\s\"'<>]+",
}

hits = defaultdict(set)


def scan(name, data):
    low = data.lower()
    for kind, values in literal.items():
        if any(v.lower().encode() in low for v in values):
            hits[kind].add(name)
    for kind, rx in patterns.items():
        if re.search(rx, data):
            hits[kind].add(name)


if sys.argv[1] == "files":
    names = git(ROOT, "ls-files", "-co", "--exclude-standard", "-z").decode().split("\0")
    names = [n for n in names if n and (ROOT / n).is_file()]
    for n in names:
        scan(n, (ROOT / n).read_bytes())
    count = f"{len(names)} files"
else:
    total = 0
    for line in git(ROOT, "cat-file", "--batch-all-objects", "--batch-check").decode().splitlines():
        sha, kind, _ = line.split()
        if kind == "tree":
            continue
        total += 1
        scan(f"{kind} {sha[:7]}", git(ROOT, "cat-file", kind, sha))
    count = f"{total} objects"

print(f"scanned {count}; compared {len(literal['real credential'])} real credentials, "
      f"{len(private_emails)} private address(es), the account folder name and {len(patterns)} patterns")
for kind in [*literal, *patterns]:
    found = sorted(hits.get(kind, ()))
    print(f"{'none ' if not found else 'FOUND'}  {kind}" + (f": {len(found)}" if found else ""))
    for name in found[:12]:
        print(f"         {name}")
