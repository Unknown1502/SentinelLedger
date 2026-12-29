"""Scenario D: provider faults INJECTED at the HTTP boundary, on an alert that closes when providers answer."""
import json, time
from common import A, call, check, note, save, send, settle, sql
DB = "sentinel_hard"
MODE = A / "provider_mode.txt"
seq = __import__("itertools").count(int(time.time()) % 900000)

def vpn(ip):
    # a fresh timestamp each time, so a repeat is a new alert and not a duplicate delivery
    return {"timestamp": f"2026-12-27T01:10:00.{next(seq):06d}Z", "title": "VPN login from usual provider", "severity": "low",
            "host": "vpn-01", "user": "mchen", "rule_id": "vpn-1", "fields": {"source_ip": ip}}

def reset():
    sql(DB, "delete from api_quota_state where provider not like 'sim:%%'")

def run(ip):
    case = settle(send(vpn(ip))[1]["case_id"])
    ev = case["investigation"]["evidence"]
    return case, {e["provider"]: (e["degraded_reason"] or e["verdict"]) + (" [cache]" if e["from_cache"] else "") for e in ev}

sql(DB, "delete from ioc_cache where namespace='live'"); reset()
base = int(time.time()) % 200
MODE.write_text("ok")
case, ev = run(f"9.9.{base}.1")
check("control: providers answer clean and the routine login closes", case["status"] == "CLOSED_BENIGN", f"{case['status']} {ev}")
for i, mode in enumerate(("timeout", "hang", "429", "500", "401", "badjson"), 2):
    reset(); MODE.write_text(mode)
    started = time.time()
    case, ev = run(f"9.9.{base}.{i}")
    valid = call("GET", f"/api/v1/cases/{case['id']}/verify-chain")[1]["valid"]
    health = {p["name"]: p["status"] for p in call("GET", "/api/v1/providers/health")[1]["providers"]}
    check(f"provider {mode}: degraded, visible, nothing invented, goes to a person",
          case["status"] == "AWAITING_APPROVAL" and case["degraded"] and valid and all(not v.startswith(("clean", "malicious", "not_listed")) for v in ev.values()),
          f"{case['status']} evidence={ev} health={health} {time.time() - started:.0f}s")
    if mode == "429":
        before = sql(DB, "select count(*) from provider_request_logs where provider='abuseipdb'")[0][0]
        case2, ev2 = run(f"9.9.{base}.50")
        after = sql(DB, "select count(*) from provider_request_logs where provider='abuseipdb'")[0][0]
        check("after a 429 the provider is not called again within Retry-After", after == before, f"{before}->{after} {ev2}")

# cache: use, expiry, stale fallback
reset(); MODE.write_text("ok")
ip = f"9.9.{base}.100"
run(ip)
calls = lambda: sum(f"ipAddress={ip}" in line for line in (A / "logs/outbound.jsonl").read_text().splitlines())
n1 = calls(); case, ev = run(ip + "")
# the second alert is identical and already closed, so it opens a new case and reads the cache
check("repeat lookup is served from cache without a request", calls() == n1 and "[cache]" in ev.get("abuseipdb", ""), f"requests {n1}->{calls()} {ev}")
sql(DB, "update ioc_cache set expires_at = now() - interval '1 second' where namespace='live' and ioc_value=%s", params=(ip,))
case, ev = run(ip)
check("an expired entry is fetched again", calls() == n1 + 1 and "[cache]" not in ev.get("abuseipdb", ""), f"requests {n1}->{calls()} {ev}")
sql(DB, "update ioc_cache set expires_at = now() - interval '1 second' where namespace='live' and ioc_value=%s", params=(ip,))
reset(); MODE.write_text("500")
case, ev = run(ip)
check("expired entry plus provider failure: shown as stale, cannot close", case["status"] == "AWAITING_APPROVAL" and "stale" in ev.get("abuseipdb", ""), f"{case['status']} {ev}")
(A / "logs/degraded_case.txt").write_text(case["id"])
hosts = sorted({json.loads(l)["url"].split("/")[2] for l in (A / "logs/outbound.jsonl").read_text().splitlines()})
check("outbound requests go only to the fixed provider hosts", set(hosts) <= {"api.abuseipdb.com", "api.vulncheck.com", "services.nvd.nist.gov", "www.cisa.gov", "www.virustotal.com"}, hosts)
MODE.write_text("ok")
save("20-providers")
