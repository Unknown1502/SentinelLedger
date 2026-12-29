"""Scenario E (duplicates), concurrency, and Scenario F (tamper) against configuration B."""
import json
import subprocess
import uuid
from concurrent.futures import ThreadPoolExecutor

from common import A, alert, call, check, note, save, send, settle, sql

DB = "sentinel_hard"


def chain_ok(case_id):
    seqs = [r[0] for r in sql(DB, "select sequence_number from ledger_entries where case_id=%s order by 1", params=(case_id,))]
    valid = call("GET", f"/api/v1/cases/{case_id}/verify-chain", "viewer")[1]["valid"]
    return valid and seqs == list(range(1, len(seqs) + 1)), len(seqs)


def count(query, *params):
    return sql(DB, query, params=params or None)[0][0]


# ---- E: duplicates
one = alert("E1 repeated delivery", host="e1", fields={"n": 1})
replies = [send(one) for _ in range(5)]
ids = {r[1]["case_id"] for r in replies}
check("same delivery 5 times: one case, first 202 then 200 duplicate",
      len(ids) == 1 and [r[0] for r in replies] == [202, 200, 200, 200, 200] and all(r[1]["duplicate"] for r in replies[1:]),
      [r[0] for r in replies])
two = alert("E2 concurrent identical delivery", host="e2", fields={"n": 2})
with ThreadPoolExecutor(20) as pool:
    replies = list(pool.map(lambda _: send(two), range(20)))
codes = sorted({r[0] for r in replies})
ids = {r[1]["case_id"] for r in replies if isinstance(r[1], dict) and "case_id" in r[1]}
rows = count("select count(*) from alerts where case_id=%s", next(iter(ids))) if ids else 0
check("same delivery 20 times at once: one case, one stored alert, no error", len(ids) == 1 and rows == 1 and max(codes) < 300,
      f"codes={codes} cases={len(ids)} rows={rows}")
base = alert("E3 near-duplicates", host="e3", fields={"n": 3})
with ThreadPoolExecutor(20) as pool:
    replies = list(pool.map(lambda i: send({**base, "event_id": f"e3-{i}"}), range(20)))
codes = sorted({r[0] for r in replies})
ids = {r[1]["case_id"] for r in replies if r[0] < 300}
note("20 concurrent deliveries differing only in delivery id", f"codes={codes} cases={len(ids)} merged={sum(bool(r[1].get('merged')) for r in replies if r[0] < 300)}")
total_rows = count("select count(*) from alerts where raw_payload->>'title'='E3 near-duplicates'")
check("... none lost or refused", len(replies) == total_rows == 20 and max(codes) < 300, f"stored={total_rows}")
for cid in ids:
    settle(cid)
check("... ledger sequences continuous in every resulting case", all(chain_ok(c)[0] for c in ids), [chain_ok(c)[1] for c in ids])
per_case_investigations = sql(DB, "select case_id, count(*) from ledger_entries where action_type='policy.decided' and case_id = any(%s::uuid[]) group by 1", params=(list(ids),))
check("... each case investigated exactly once", all(n == 1 for _, n in per_case_investigations), per_case_investigations and [n for _, n in per_case_investigations])

key = f"audit-{uuid.uuid4().hex}"
first = send(alert("E4 key reuse", host="e4"), headers={"Idempotency-Key": key})
second = send(alert("E4 something else", host="e4"), headers={"Idempotency-Key": key})
check("Idempotency-Key reused for a different alert is refused", first[0] == 202 and second[0] == 409, f"{first[0]} then {second[0]}")

for label, field, filler in (("title", "title", "T"), ("host", "host", "h"), ("user", "user", "u")):
    long = filler * 320
    a = alert("E5 long values", host="e5", user="e5")
    a[field] = long + "-AAAA"
    b = {**a, field: long + "-BBBB"}
    ra, rb = send(a)[1], send(b)[1]
    check(f"alerts differing only past 300 characters of {label} stay separate", ra["case_id"] != rb["case_id"] and not rb["merged"],
          f"{ra['case_id'][:8]} vs {rb['case_id'][:8]} merged={rb['merged']}")

# ---- concurrent human decisions
waiting = send(alert("F0 concurrent decisions", host="f0"))[1]["case_id"]
settle(waiting)
with ThreadPoolExecutor(10) as pool:
    replies = list(pool.map(lambda i: call("POST", f"/api/v1/cases/{waiting}/approve", "analyst",
                                           {"decision": "override_benign", "reason": f"concurrent decision {i}"}), range(10)))
codes = sorted(r[0] for r in replies)
approvals = count("select count(*) from ledger_entries where case_id=%s and action_type like 'approval.%%'", waiting)
check("10 simultaneous decisions on one case: exactly one wins", codes == [200] + [409] * 9 and approvals == 1, f"codes={codes} ledger approvals={approvals}")

# ---- F: tamper
target = send(alert("F1 tamper target", host="f1", fields={"note": "original"}))[1]["case_id"]
settle(target)
call("POST", f"/api/v1/cases/{target}/approve", "analyst", {"decision": "escalate", "reason": "recorded before tampering"})
before = call("GET", f"/api/v1/cases/{target}/verify-chain")[1]
check("F: normal verification", before["valid"], f"{before['verified_entries']} entries")

attempts = {
    "update an entry": f"update ledger_entries set output_json='{{}}' where case_id='{target}' and sequence_number=1",
    "delete an entry": f"delete from ledger_entries where case_id='{target}' and sequence_number=1",
    "truncate the ledger": "truncate ledger_entries",
    "disable the triggers": "alter table ledger_entries disable trigger all",
    "switch off triggers for the session": "set session_replication_role = replica",
    "drop the table": "drop table ledger_entries cascade",
    "grant itself superuser": "alter role sentinel_app superuser",
    "close a case without a record": f"update cases set status='CLOSED_BENIGN' where id='{waiting.replace(waiting, target)}'",
}
for label, statement in attempts.items():
    try:
        sql(DB, statement, "sentinel_app")
        check(f"F: application role cannot {label}", False, "statement succeeded")
    except Exception as e:
        check(f"F: application role cannot {label}", True, str(e).splitlines()[0])
try:
    sql(DB, attempts["update an entry"])
    check("F: ordinary superuser update is stopped by the trigger", False, "succeeded")
except Exception as e:
    check("F: ordinary superuser update is stopped by the trigger", True, str(e).splitlines()[0])
(A / "logs/tamper_case.txt").write_text(target)
save("11-dup-tamper")
