"""Send alerts from the dataset to the running demo API and print what was decided, one at a time.

    python submission/send_alert.py BM-01 [BM-07 ...]

A presentation helper, not part of the product. It uses only the public API and reads the demo admin token
from backend/.env. Run it against a demo stack (APP_ENV=demo). For a hosted demo set SENTINEL_API_URL,
SENTINEL_WEB_URL and SENTINEL_ENV_FILE (the settings file that holds that deployment's tokens).
"""
import json
import os
import re
import sys
import time
import uuid
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
API = os.environ.get("SENTINEL_API_URL", "http://127.0.0.1:8000").rstrip("/") + "/api/v1"
WEB = os.environ.get("SENTINEL_WEB_URL", "http://localhost:3000").rstrip("/")
ENV_FILE = ROOT / os.environ.get("SENTINEL_ENV_FILE", "backend/.env")


def main(ids: list[str]) -> int:
    dataset = json.loads((ROOT / "eval" / "sample_alerts.json").read_text(encoding="utf-8"))
    items = {item["id"]: item for item in dataset}
    if not ids or any(i not in items for i in ids):
        print(f"usage: send_alert.py ID [ID ...]; IDs are {', '.join(items)}", file=sys.stderr)
        return 2
    token = re.search(r"adam:admin:([0-9a-f]+)", ENV_FILE.read_text(encoding="utf-8"))
    if token is None:
        print(f"no admin token named 'adam' in {ENV_FILE}", file=sys.stderr)
        return 2
    with httpx.Client(base_url=API, headers={"Authorization": f"Bearer {token[1]}"}, timeout=30) as api:
        for item_id in ids:
            send(api, item_id, items[item_id])
    return 0


def send(api: httpx.Client, item_id: str, item: dict) -> None:
    alert = json.loads(json.dumps(item["alert"]))
    run = uuid.uuid4().hex[:6]
    for key in ("id", "event_id"):  # a new delivery, so a repeat is not answered as the same request
        if key in alert:
            alert[key] = f"{alert[key]}-{run}"
    sent = api.post("/ingest", json={"source": item["source"], "alert": alert})
    sent.raise_for_status()
    case_id = sent.json()["case_id"]
    for _ in range(120):
        case = api.get(f"/cases/{case_id}").json()
        if case["status"] not in ("QUEUED", "INVESTIGATING"):
            break
        time.sleep(0.5)
    chain = api.get(f"/cases/{case_id}/verify-chain").json()

    print(f"\n{item_id}  {case['title']}")
    if sent.json()["merged"]:
        print("  merged into an open case with identical content (reset the demo database to avoid this)")
    print(f"  status       {case['status']}")
    result = case["investigation"]
    if result.get("policy"):
        investigator, skeptic, content = result["investigator"], result["skeptic"], result["bundle"]["content"]
        print(f"  investigator {investigator['verdict']} {float(investigator['confidence']):.2f}   "
              f"skeptic {skeptic['verdict']}, content {skeptic['injection_assessment']}")
        print(f"  content      {content['assessment']}  {'; '.join(content['reasons'])}")
        for record in result["evidence"]:
            flags = [f for f, on in (("SIMULATED", record["simulated"]), ("cached", record["from_cache"]),
                                     (f"degraded: {record['degraded_reason']}", record["degraded"])) if on]
            print(f"  evidence     {record['provider']:<13} {record['indicator'][:20]:<20} "
                  f"{record['verdict']:<11} {', '.join(flags)}")
        checks = result["policy"]["checks"]
        failed = [f"{c['id']} {c['description']}" for c in checks if not c["passed"]]
        print(f"  gate         {len(checks) - len(failed)} of {len(checks)} checks passed")
        for line in failed:
            print(f"    failed     {line}")
    print(f"  ledger       {chain['verified_entries']} entries, chain {'intact' if chain['valid'] else 'BROKEN'}")
    print(f"  case         {WEB}/cases/{case_id}")


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
