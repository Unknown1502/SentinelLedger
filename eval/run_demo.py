"""Send the six demonstration alerts to a running API and print what happened to each.

    SENTINEL_URL=http://127.0.0.1:8000 SENTINEL_TOKEN=<admin token> python eval/run_demo.py

The token needs the admin role (it both ingests and reads). Run the stack with APP_ENV=demo.
Set SIMULATE_VT_429=true to see the VirusTotal rate-limit fallback.
"""
import json
import os
import sys
import time
import uuid
from pathlib import Path

import httpx

ALERTS = Path(__file__).resolve().parent / "demo_alerts.json"


def main() -> int:
    url = os.environ.get("SENTINEL_URL", "http://127.0.0.1:8000")
    token = os.environ.get("SENTINEL_TOKEN")
    if not token:
        print("set SENTINEL_TOKEN to an admin API token", file=sys.stderr)
        return 2
    run = uuid.uuid4().hex[:6]
    failed = 0
    with httpx.Client(base_url=f"{url}/api/v1", headers={"Authorization": f"Bearer {token}"}, timeout=30) as api:
        for item in json.loads(ALERTS.read_text(encoding="utf-8")):
            # A per-run host suffix keeps a second run from being treated as a redelivery of the first.
            alert = json.loads(json.dumps(item["alert"]))
            if "id" in alert:
                alert["id"] = f"{alert['id']}-{run}"
            if "event_id" in alert:
                alert["event_id"] = f"{alert['event_id']}-{run}"
            sent = api.post("/ingest", json={"source": item["source"], "alert": alert})
            sent.raise_for_status()
            case_id = sent.json()["case_id"]
            for _ in range(300):
                case = api.get(f"/cases/{case_id}").json()
                if case["status"] not in ("QUEUED", "INVESTIGATING"):
                    break
                time.sleep(1)
            chain = api.get(f"/cases/{case_id}/verify-chain").json()
            failed += case["status"] in ("QUEUED", "INVESTIGATING", "FAILED") or not chain["valid"]
            merged = " (merged into an open case)" if sent.json()["merged"] else ""
            print(f"{item['id']}  {case['status']:<22} chain {'ok' if chain['valid'] else 'BROKEN'}  "
                  f"{item['shows']}{merged}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
