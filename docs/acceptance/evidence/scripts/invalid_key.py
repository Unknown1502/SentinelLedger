"""Scenario D: a deliberately invalid AbuseIPDB key against the live service."""
import time
from common import alert, call, check, note, save, send, settle

ids = []
for n in (1, 2):
    a = alert(f"Audit invalid credential check {n} {time.time():.0f}", user=f"audit-cred-{n}", fields={"source_ip": "185.220.101.5"})
    status, body, _ = send(a)
    assert status == 202, (status, body)
    case = settle(body["case_id"], timeout=600)
    evidence = {e["provider"]: (e["verdict"], e["degraded_reason"], e["simulated"], e["observation"][:90]) for e in case["investigation"]["evidence"]}
    checks = [c["id"] for c in case["investigation"]["policy"]["checks"] if not c["passed"]]
    valid = call("GET", f"/api/v1/cases/{case['id']}/verify-chain")[1]["valid"]
    note(f"alert {n} case {case['id']}", f"status={case['status']} evidence={evidence} failed_checks={checks} chain_valid={valid}")
    check(f"alert {n}: rejected key shows as degraded, case is not closed",
          evidence["abuseipdb"][1] and case["status"] == "AWAITING_APPROVAL" and valid,
          f"{case['status']} abuseipdb={evidence['abuseipdb']}")
    ids.append(case["id"])
note("provider health", call("GET", "/api/v1/providers/health")[1])
save("24-invalid-key")
