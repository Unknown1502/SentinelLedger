"""Phase 4: a concurrent burst across two API processes (four workers) sharing one database."""
import json
import time
from concurrent.futures import ThreadPoolExecutor

from common import A, alert, call, check, note, save, send, sql

DB = "sentinel_hard"
N, VT_PER_MINUTE, ABUSE_PER_DAY = 150, 4, 7
PORTS = ["http://127.0.0.1:8000", "http://127.0.0.1:8001"]
marker = f"load-{int(time.time())}"


def one(i):
    body = alert(f"{marker} burst {i}", host=f"l-{i}", severity="high",
                 fields={"src_ip": f"45.{i % 200}.{(i * 7) % 250}.{i % 250 + 1}", "sha256": f"{i:064x}"})
    return send(body, base=PORTS[i % 2])


started = time.time()
with ThreadPoolExecutor(40) as pool:
    replies = list(pool.map(one, range(N)))
ingest_seconds = time.time() - started
codes = sorted({r[0] for r in replies})
ids = [r[1]["case_id"] for r in replies if r[0] == 202]
check(f"{N} simultaneous alerts across two processes are all accepted", len(set(ids)) == N, f"codes={codes} cases={len(set(ids))} in {ingest_seconds:.1f}s")

while time.time() - started < 300:
    left = sql(DB, "select count(*) from cases where id = any(%s::uuid[]) and status in ('QUEUED','INVESTIGATING')", params=(ids,))[0][0]
    if not left:
        break
    time.sleep(1)
states = dict(sql(DB, "select status, count(*) from cases where id = any(%s::uuid[]) group by 1", params=(ids,)))
check("every case reaches a final state", left == 0 and set(states) <= {"AWAITING_APPROVAL", "CLOSED_BENIGN"}, f"{states} after {time.time() - started:.0f}s")
per = sql(DB, """select n, count(*) from (select case_id, count(*) filter (where action_type='policy.decided') n from ledger_entries
                 where case_id = any(%s::uuid[]) group by 1) t group by 1""", params=(ids,))
check("each case was decided exactly once (no double processing)", dict(per) == {1: N}, f"decisions-per-case histogram {dict(per)}")
attempts = dict(sql(DB, "select attempts, count(*) from cases where id = any(%s::uuid[]) group by 1", params=(ids,)))
note("attempts per case", attempts)
errors = {name: (A / "logs" / f"{name}.log").read_text(errors="replace").count('"level": "ERROR"') for name in ("14-api-B8000", "14-api-B8001")}
work = {name: (A / "logs" / f"{name}.log").read_text(errors="replace").count("simulated") for name in errors}
check("no errors logged by either process", sum(errors.values()) == 0, errors)

vt = sql(DB, """select max(c) from (select count(*) over (order by reserved_at range between interval '60 seconds' preceding and current row) c
                from provider_request_logs where provider='sim:virustotal') t""")[0][0]
check(f"concurrent quota: VirusTotal never exceeds {VT_PER_MINUTE} requests in any 60 s", (vt or 0) <= VT_PER_MINUTE, f"peak={vt}")
day = sql(DB, "select day_count from api_quota_state where provider='sim:abuseipdb'")[0][0]
logged = sql(DB, "select count(*) from provider_request_logs where provider='sim:abuseipdb'")[0][0]
check(f"concurrent quota: AbuseIPDB daily limit {ABUSE_PER_DAY} is not overshot", day <= ABUSE_PER_DAY and logged <= ABUSE_PER_DAY, f"day_count={day} logged={logged}")
reasons = dict(sql(DB, """select e->>'degraded_reason', count(*) from cases c, jsonb_array_elements(c.investigation->'evidence') e
                          where c.id = any(%s::uuid[]) and (e->>'degraded')::bool group by 1""", params=(ids,)))
note("evidence marked degraded, by reason", reasons)
closed = states.get("CLOSED_BENIGN", 0)
check("no case with exhausted quota was closed", closed == 0, f"closed={closed}")
save("14-load")
