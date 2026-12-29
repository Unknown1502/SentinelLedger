"""Start and stop the audited services by name. Audit tooling; not part of the product.

    python stack.py start api  [--port 8000] [--log NAME] [KEY=VALUE ...]
    python stack.py start web  [--port 3000] [--api http://127.0.0.1:8000]
    python stack.py stop NAME          (hard kill of that process tree, like a crash)
    python stack.py status
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

A = Path(__file__).resolve().parents[1]
STATE = A / "pids.json"


def load():
    return json.loads(STATE.read_text()) if STATE.exists() else {}


def main():
    command, *rest = sys.argv[1:]
    state = load()
    if command == "status":
        print(json.dumps(state))
        return
    name = rest.pop(0)
    if command == "stop":
        info = state.pop(name, None)
        if info:
            done = subprocess.run(["taskkill", "/F", "/T", "/PID", str(info["pid"])], capture_output=True, text=True)
            print(f"stopped {name} (pid {info['pid']}): {done.returncode}")
        STATE.write_text(json.dumps(state))
        return
    opts = {"--port": None, "--log": name, "--api": "http://127.0.0.1:8000", "--script": None}
    env = dict(os.environ)
    while rest:
        item = rest.pop(0)
        if item in opts:
            opts[item] = rest.pop(0)
        else:
            key, _, value = item.partition("=")
            env[key] = value
    if name.startswith("web"):
        port = opts["--port"] or "3000"
        env["API_URL"] = opts["--api"]
        args = ["cmd", "/c", "npm", "run", "start", "--", "-H", "127.0.0.1", "-p", port]
        cwd = A / "src" / "frontend"
    else:
        port = opts["--port"] or "8000"
        env["PORT"] = port
        python = str(A / "src" / ".venv" / "Scripts" / "python.exe")
        args = [python, opts["--script"]] if opts["--script"] else [python, "-m", "app.serve"]
        cwd = A / "src" / "backend"
    log = open(A / "logs" / f"{opts['--log']}.log", "a", encoding="utf-8")
    log.write(f"--- start {name} {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} port {port}\n")
    log.flush()
    process = subprocess.Popen(args, cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT,
                               stdin=subprocess.DEVNULL,
                               creationflags=subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW)
    state[name] = {"pid": process.pid, "port": port}
    STATE.write_text(json.dumps(state))
    print(f"started {name} pid {process.pid} port {port}")


main()
