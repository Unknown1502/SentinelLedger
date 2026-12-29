"""Add the release run's evidence to the repository, sanitised. Adds files; removes nothing.

    python release_collect.py <repo>
"""
import re
import shutil
import sys
from pathlib import Path

A = Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[1]) / "docs/acceptance/evidence"
FILES = {
    "logs": ["51-release-targeted.log", "52-release-workflow.log", "52a-release-workflow-driver-errors.log",
             "52-api.log", "52-web.log", "52-web-build.log", "52-e2e-api.log", "52-e2e-web.log",
             "53-provision-red.log", "53-provision-green.log", "54-full-suite-f1e8406.log",
             "55-playwright-f1e8406.log", "56-adversarial-f1e8406.log", "57-demo-rehearsal.log",
             "52-demo-api.log"],
    "shots": ["51-release-case.png", "52-release-approved.png", "53-release-verified.png"],
    "scripts": ["release_run.py", "release_ui.js", "e2e_run.py", "release_scan.py", "release_collect.py", "demo_rehearsal.py"],
}
user = Path.home().name
SUBSTITUTIONS = [
    (re.compile(re.escape(str(A)).replace(r"\\", r"(?:\\\\|\\|/)"), re.I), "<audit>"),
    (re.compile(r"(?:[A-Z]:|/c)(?:\\\\|\\|/)Users(?:\\\\|\\|/)" + re.escape(user), re.I), "<home>"),
    (re.compile(r"\b" + re.escape(user) + r"\b", re.I), "<user>"),
    (re.compile(r"(?:(?:[A-Z]:)?[^\s\"']*?)OneDrive(?:\\\\|\\|/)Desktop(?:\\\\|\\|/)New folder", re.I), "<workspace>"),
    # passwords of throwaway test roles, whole or shortened by the assertion diff
    (re.compile(r"PASSWORD '[^']*'"), "PASSWORD '<throwaway>'"),
    (re.compile(r"\b[0-9a-f]{6,47}\.\.\.[0-9a-f]{6,47}\b"), "<throwaway-secret>"),
    (re.compile(r"\b[0-9a-f]{48}\b"), "<throwaway-secret>"),
]
for folder, names in FILES.items():
    for name in names:
        source, target = A / folder / name, OUT / folder / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if source.suffix == ".png":
            shutil.copyfile(source, target)
            continue
        text = source.read_bytes().decode("utf-8", "replace")
        if source != Path(__file__).resolve():
            for pattern, replacement in SUBSTITUTIONS:
                text = pattern.sub(replacement, text)
        target.write_text(text, encoding="utf-8", newline="\n")
print("copied", sum(map(len, FILES.values())), "files")
