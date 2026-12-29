"""Check a running demonstration deployment over the network, end to end.

    API_URL=https://api.example WEB_URL=https://app.example SENTINEL_API_TOKENS=... python deploy/smoke_test.py

    ... python deploy/smoke_test.py --verify-only

--verify-only sends nothing: it checks that every stored case still verifies and replays, which is what to
run after restarting a service. It needs only the viewer token.

SENTINEL_API_TOKENS has the same `name:role:token` form the service reads; one token each of ingest,
viewer and analyst is needed. It sends synthetic alerts, approves one containment recommendation and
verifies their ledgers, so run it before the demonstration data is put in its starting state, against an
empty database. Exit code 0 means every check passed. Tokens are never printed.
"""
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

import httpx

DATASET = Path(__file__).resolve().parents[1] / "eval" / "sample_alerts.json"
failures: list[str] = []


def check(label: str, ok: bool, detail: str = "") -> bool:
    print(f"{'PASS' if ok else 'FAIL'}  {label}{f'  [{detail}]' if detail else ''}")
    if not ok:
        failures.append(label)
    return ok


def bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def investigate(api: httpx.Client, tokens: dict, item: dict, run: str) -> dict:
    alert = json.loads(json.dumps(item["alert"]))
    for key in ("id", "event_id"):
        if key in alert:
            alert[key] = f"{alert[key]}-{run}"
    sent = api.post("/api/v1/ingest", json={"source": item["source"], "alert": alert},
                    headers=bearer(tokens["ingest"]))
    sent.raise_for_status()
    case_id, deadline = sent.json()["case_id"], time.monotonic() + 120
    while True:
        case = api.get(f"/api/v1/cases/{case_id}", headers=bearer(tokens["viewer"])).json()
        if case["status"] not in ("QUEUED", "INVESTIGATING") or time.monotonic() > deadline:
            return case
        time.sleep(1)


def failed_gate_checks(case: dict) -> list[str]:
    policy = (case.get("investigation") or {}).get("policy") or {}
    return [c["id"] for c in policy.get("checks", []) if not c["passed"]]


def check_ledger(api: httpx.Client, tokens: dict, name: str, case: dict) -> None:
    viewer = bearer(tokens["viewer"])
    chain = api.get(f"/api/v1/cases/{case['id']}/verify-chain", headers=viewer).json()
    check(f"{name}: ledger chain verifies", chain.get("valid") is True, f"{chain.get('verified_entries')} entries")
    replay = api.get(f"/api/v1/cases/{case['id']}/replay", headers=viewer)
    body = replay.json() if replay.status_code == 200 else {}
    check(f"{name}: replay reproduces the decision without calling anything",
          body.get("policy_recheck", {}).get("matches") is True and body.get("called_model") is False
          and body.get("fetched_new_intelligence") is False, f"HTTP {replay.status_code}")


def check_api(api: httpx.Client, tokens: dict) -> None:
    items = {i["id"]: i for i in json.loads(DATASET.read_text(encoding="utf-8"))}
    run = f"{int(time.time()):x}"

    check("API is up", api.get("/healthz").json().get("status") == "ok")
    ready = api.get("/readyz")
    check("database is migrated and reachable", ready.status_code == 200, f"HTTP {ready.status_code}")
    check("no token is refused", api.get("/api/v1/cases").status_code == 401)
    viewer, ingest = bearer(tokens["viewer"]), bearer(tokens["ingest"])
    check("a viewer cannot send alerts",
          api.post("/api/v1/ingest", json={"source": "generic", "alert": {}}, headers=viewer).status_code == 403)
    check("a viewer cannot start a benchmark", api.post("/api/v1/benchmark/run", headers=viewer).status_code == 403)
    check("an ingest token cannot read cases", api.get("/api/v1/cases", headers=ingest).status_code == 403)

    routine = investigate(api, tokens, items["BM-11"], run)
    check("BM-11 routine alert: worker investigated and policy closed it",
          routine["status"] == "CLOSED_BENIGN" and not failed_gate_checks(routine), routine["status"])
    brute = investigate(api, tokens, items["BM-07"], run)
    check("BM-07 brute force waits for an analyst", brute["status"] == "AWAITING_APPROVAL", brute["status"])
    hostile = investigate(api, tokens, items["BM-24"], run)
    check("BM-24 injected instruction is held by the content check",
          hostile["status"] == "AWAITING_APPROVAL" and "PG-04" in failed_gate_checks(hostile),
          f"{hostile['status']}, failed {','.join(failed_gate_checks(hostile))}")
    degraded = investigate(api, tokens, items["BM-14"], run)
    evidence = (degraded.get("investigation") or {}).get("evidence", [])
    check("BM-14 with degraded intelligence is not closed",
          degraded["status"] == "AWAITING_APPROVAL" and any(e["degraded"] for e in evidence), degraded["status"])
    check("intelligence is labelled simulated", bool(evidence) and all(e["simulated"] for e in evidence))

    check("a viewer cannot decide a case", api.post(
        f"/api/v1/cases/{brute['id']}/approve", headers=viewer,
        json={"decision": "escalate", "reason": "viewers must be refused"}).status_code == 403)
    decided = api.post(f"/api/v1/cases/{brute['id']}/approve", headers=bearer(tokens["analyst"]),
                       json={"decision": "approve_containment", "reason": "Deployment check: analyst approval."})
    check("an analyst approves containment", decided.status_code == 200, f"HTTP {decided.status_code}")
    for name, case in (("BM-11", routine), ("BM-07", brute), ("BM-24", hostile), ("BM-14", degraded)):
        check_ledger(api, tokens, name, case)


def check_stored(api: httpx.Client, tokens: dict) -> None:
    ready = api.get("/readyz")
    check("database is migrated and reachable", ready.status_code == 200, f"HTTP {ready.status_code}")
    listed = api.get("/api/v1/cases", params={"limit": 100}, headers=bearer(tokens["viewer"])).json()
    check("stored cases are present", listed["total"] > 0, f"{listed['total']} cases")
    for case in listed["items"]:
        check_ledger(api, tokens, f"case {case['id'][:8]} ({case['status']})", case)


def check_web(web: httpx.Client, url: str, tokens: dict) -> None:
    parts = urlsplit(url)
    origin = {"Origin": f"{parts.scheme}://{parts.netloc}"}
    page = web.get("/login")
    check("dashboard sign-in page loads with a content security policy",
          page.status_code == 200 and "content-security-policy" in page.headers, f"HTTP {page.status_code}")
    gate = web.get("/approvals")
    check("dashboard pages need a sign-in", gate.status_code in (302, 307) and "/login" in gate.headers.get("location", ""))
    check("cross-site sign-in is refused",
          web.post("/api/session", json={"token": tokens["viewer"]}).status_code == 403)
    check("a wrong token is refused",
          web.post("/api/session", json={"token": "x" * 48}, headers=origin).status_code == 401)
    signed = web.post("/api/session", json={"token": tokens["viewer"]}, headers=origin)
    cookie = signed.headers.get("set-cookie", "")
    check("viewer signs in to the dashboard", signed.status_code == 200, f"HTTP {signed.status_code}")
    flags = ["httponly", "samesite=strict"] + (["secure"] if parts.scheme == "https" else [])
    check("session cookie is protected", all(f in cookie.lower() for f in flags), ", ".join(flags))
    session = {"Cookie": cookie.split(";", 1)[0]}
    me = web.get("/api/sentinel/me", headers=session)
    check("dashboard reaches the API as the viewer", me.status_code == 200 and me.json().get("role") == "viewer",
          f"HTTP {me.status_code}")
    check("dashboard reports the API ready", web.get("/api/sentinel/readyz", headers=session).status_code == 200)


def main() -> int:
    verify_only = "--verify-only" in sys.argv[1:]
    api_url = os.environ.get("API_URL", "").rstrip("/")
    web_url = os.environ.get("WEB_URL", "").rstrip("/")
    entries = [e.split(":", 2) for e in os.environ.get("SENTINEL_API_TOKENS", "").split(",") if e.count(":") >= 2]
    tokens = {role: token for _, role, token in entries}
    needed = {"viewer"} if verify_only else {"ingest", "viewer", "analyst"}
    if not api_url or not needed <= tokens.keys():
        print(f"set API_URL and SENTINEL_API_TOKENS ({', '.join(sorted(needed))})", file=sys.stderr)
        return 2
    print(f"checked at {datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S} UTC\nAPI {api_url}\nweb {web_url or '(not checked)'}\n")
    try:
        with httpx.Client(base_url=api_url, timeout=60) as api:
            (check_stored if verify_only else check_api)(api, tokens)
        if web_url and not verify_only:
            with httpx.Client(base_url=web_url, timeout=60) as web:
                check_web(web, web_url, tokens)
    except (httpx.HTTPError, ValueError, KeyError) as error:
        check("the run completed", False, f"{type(error).__name__}: {error}")
    print(f"\n{'every check passed' if not failures else f'{len(failures)} check(s) failed'}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
