import json, sys, time
from common import A, alert, call, note, now, send, settle, sql
DB = "sentinel_hard"
def row(cid): return sql(DB, "select status, attempts, extract(epoch from lease_until - now())::int from cases where id=%s", params=(cid,))[0]
def ledger(cid): return [r[0] for r in sql(DB, "select action_type from ledger_entries where case_id=%s order by sequence_number", params=(cid,))]
if sys.argv[1] == "start":
    cid = send(alert("R1 killed during investigation", host="r1"))[1]["case_id"]
    (A / "logs/crash_case.txt").write_text(cid)
    time.sleep(5)
    note(now() + " before the kill: status, attempts, lease seconds left", row(cid))
    note("ledger before", ledger(cid))
    note("checkpoints before", sql(DB, "select count(*) from checkpoints where thread_id=%s", params=(cid,))[0][0])
else:
    cid = (A / "logs/crash_case.txt").read_text()
    note(now() + " status, attempts, lease seconds left", row(cid))
    note("ledger", ledger(cid))
    note("chain", call("GET", f"/api/v1/cases/{cid}/verify-chain")[1]["valid"])
