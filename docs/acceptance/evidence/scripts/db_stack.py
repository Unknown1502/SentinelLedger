"""Start and stop the API and the built dashboard. Only processes started here are stopped."""
import os
import subprocess
import time
import urllib.request
from datetime import datetime, timezone

from db_common import A, REPO

API_PY = str(A / "src/.venv/Scripts/python.exe")  # runtime requirements only
PRODUCTION = {  # live providers and the local model; nothing simulated
    "APP_ENV": "production", "PROVIDER_MODE": "live", "ENABLE_NVD": "true", "ENABLE_CISA_KEV": "true",
    "ABUSEIPDB_API_KEY": "", "VULNCHECK_API_TOKEN": "", "VIRUSTOTAL_API_KEY": "", "NVD_API_KEY": "",
    "ANTHROPIC_API_KEY": "", "LLM_API_KEY": "", "LLM_PROVIDER": "openai_compatible", "SKEPTIC_PROVIDER": "",
    "LLM_BASE_URL": "http://127.0.0.1:11434/v1", "INVESTIGATOR_MODEL": "qwen2.5:7b-instruct",
    "SKEPTIC_MODEL": "qwen2.5:7b-instruct", "LLM_TIMEOUT_SECONDS": "300", "AUTOCLOSE_PROFILES": "",
    "SIMULATE_VT_429": "false", "PORT": "8000"}
processes = {}


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def start(name, args, cwd, env):
    log = open(A / "logs" / f"db-{name}.log", "a", encoding="utf-8")
    processes[name] = subprocess.Popen(
        args, cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW)
    print(f"{stamp()}  INFO  started {name} (pid {processes[name].pid})", flush=True)


def start_api(settings, name="api"):
    start(name, [API_PY, "-m", "app.serve"], REPO / "backend", {**os.environ, **settings})
    wait_for("http://127.0.0.1:8000/readyz")


def start_web():
    start("web", ["cmd", "/c", "npm", "run", "start", "--", "-H", "127.0.0.1", "-p", "3000"],
          A / "release-web", {**os.environ, "API_URL": "http://127.0.0.1:8000"})
    wait_for("http://127.0.0.1:3000/login")


def stop(name):
    process = processes.pop(name)
    subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True)  # no clean shutdown
    process.wait(timeout=30)
    print(f"{stamp()}  INFO  killed {name} (pid {process.pid})", flush=True)


def stop_all():
    for name in list(processes):
        stop(name)


def wait_for(url, seconds=90):
    end = time.time() + seconds
    while True:
        try:
            with urllib.request.urlopen(url, timeout=3) as response:
                return response.status
        except OSError:
            if time.time() > end:
                raise
            time.sleep(1)
