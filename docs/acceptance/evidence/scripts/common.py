"""Shared helpers for the audit drivers: HTTP against the running API, SQL with psql-like queries."""
import json
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import psycopg

A = Path(__file__).resolve().parents[1]
env = (A / "src/backend/.env").read_text(encoding="utf-8")
TOKENS = {p.split(":")[1]: p.split(":")[2] for p in re.search(r"(?m)^SENTINEL_API_TOKENS=(.*)$", env)[1].strip().split(",")}
PW = {n: (A / f"{n}.pw").read_text() for n in ("pg_super", "owner", "app")}
results = []


def call(method, path, role="admin", body=None, *, base="http://127.0.0.1:8000", token=None, headers=None, raw=None,
         timeout=30):
    head = {"Content-Type": "application/json", **(headers or {})}
    bearer = token if token is not None else TOKENS.get(role)
    if bearer:
        head["Authorization"] = f"Bearer {bearer}"
    data = raw if raw is not None else json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(base + path, data=data, headers=head, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as r:
            text = r.read()
            return r.status, json.loads(text) if text else None, dict(r.headers)
    except urllib.error.HTTPError as e:
        text = e.read()
        try:
            return e.code, json.loads(text), dict(e.headers)
        except ValueError:
            return e.code, text[:200], dict(e.headers)


def send(alert, source="generic", **kwargs):
    return call("POST", "/api/v1/ingest", "ingest", {"source": source, "alert": alert}, **kwargs)


def settle(case_id, timeout=120, base="http://127.0.0.1:8000"):
    end = time.time() + timeout
    while time.time() < end:
        case = call("GET", f"/api/v1/cases/{case_id}", "viewer", base=base)[1]
        if case["status"] not in ("QUEUED", "INVESTIGATING"):
            return case
        time.sleep(0.5)
    raise TimeoutError(f"case {case_id} still {case['status']}")


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def alert(title, **extra):
    return {"timestamp": now(), "title": title, "severity": "medium", **extra}


def sql(database, query, user="postgres", params=None, autocommit=True):
    key = {"postgres": "pg_super", "sentinel_app": "app", "sentinel_owner": "owner"}[user]
    with psycopg.connect(f"host=127.0.0.1 port=55433 dbname={database} user={user} password={PW[key]}",
                         autocommit=autocommit) as db:
        cur = db.execute(query, params)
        return cur.fetchall() if cur.description else cur.rowcount


def check(name, ok, detail=""):
    results.append({"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "check": name, "ok": bool(ok),
                    "detail": str(detail)[:400]})
    print(f"{'PASS' if ok else 'FAIL'}  {name}  :: {str(detail)[:300]}", flush=True)


def note(name, detail):
    results.append({"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "check": name, "ok": None,
                    "detail": str(detail)[:600]})
    print(f"INFO  {name}  :: {str(detail)[:500]}", flush=True)


def save(name):
    (A / "logs" / f"{name}.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
    print(f"\n{sum(r['ok'] is True for r in results)} pass, {sum(r['ok'] is False for r in results)} fail")
