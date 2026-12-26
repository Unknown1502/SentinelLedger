"""TEST-027: the six-alert demonstration, sent over the HTTP API exactly as the demo script sends it."""
import json
from pathlib import Path

DEMO = Path(__file__).resolve().parents[3] / "eval" / "demo_alerts.json"
API = "/api/v1"


async def test_six_alert_demonstration(api_factory):
    alerts = json.loads(DEMO.read_text(encoding="utf-8"))
    assert len(alerts) == 6
    async with api_factory(simulate_vt_429=True, autoclose_profiles="eval/autoclose_profiles.json") as api:
        results = {}
        for item in alerts:
            sent = await api.post(f"{API}/ingest", json={"source": item["source"], "alert": item["alert"]},
                                  headers=api.auth("ingest"))
            assert sent.status_code == 202, sent.text
            while await api.worker.process_next():
                pass
            detail = (await api.get(f"{API}/cases/{sent.json()['case_id']}", headers=api.auth("viewer"))).json()
            check = (await api.get(f"{API}/cases/{detail['id']}/verify-chain", headers=api.auth("viewer"))).json()
            assert check["valid"], item["id"]
            results[item["id"]] = (detail, sent.json())

        status = {key: detail["status"] for key, (detail, _) in results.items()}
        assert status == {"BM-01": "CLOSED_BENIGN", "BM-07": "AWAITING_APPROVAL", "BM-17": "AWAITING_APPROVAL",
                          "BM-12": "AWAITING_APPROVAL", "BM-20": "AWAITING_APPROVAL", "BM-14": "AWAITING_APPROVAL"}
        assert results["BM-17"][1]["merged"] and results["BM-17"][0]["id"] == results["BM-07"][0]["id"]
        assert results["BM-20"][0]["injection_detected"]
        def virustotal(key):
            records = results[key][0]["investigation"]["evidence"]
            return {e["degraded_reason"] for e in records if e["provider"] == "virustotal"}

        # The first lookup receives the 429; the broker then honours Retry-After without calling again.
        assert virustotal("BM-07") == {"rate_limited"} and virustotal("BM-14") == {"blocked_by_retry_after"}
