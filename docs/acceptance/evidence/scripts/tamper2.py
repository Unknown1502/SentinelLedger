"""Scenario F, part 2: what verification catches when rows are altered underneath the application."""
import json

from common import A, alert, call, check, note, save, send, settle, sql

DB = "sentinel_hard"


def force(statement, params=None):
    """A database administrator switching the triggers off (never possible for the application role)."""
    sql(DB, "set session_replication_role = replica; " + statement if not params else
        "set session_replication_role = replica; " + statement % params)


def fresh(title, **extra):
    cid = send(alert(title, **extra))[1]["case_id"]
    settle(cid)
    return cid


def state(cid):
    v = call("GET", f"/api/v1/cases/{cid}/verify-chain")[1]
    status, body, _ = call("GET", f"/api/v1/cases/{cid}/replay")
    return v, status, body


edited = (A / "logs/tamper_case.txt").read_text()
force(f"update ledger_entries set output_json = jsonb_set(output_json, '{{title}}', '\"rewritten\"') where case_id='{edited}' and sequence_number=1")
v, status, body = state(edited)
check("forced edit of entry 1 is detected", not v["valid"] and v["broken_at_sequence"] == 1, v)
check("replay of the edited case is refused", status == 409, f"{status} {body}")

cut = fresh("F2 truncation target", host="f2")
force(f"delete from ledger_entries where case_id='{cut}' and sequence_number = (select max(sequence_number) from ledger_entries where case_id='{cut}')")
v, status, _ = state(cut)
check("removing the newest entry is detected", not v["valid"], v["broken_at_sequence"])
check("replay of the truncated case is refused", status == 409, status)

gap = fresh("F3 gap target", host="f3")
force(f"delete from ledger_entries where case_id='{gap}' and sequence_number = 3")
v, status, _ = state(gap)
check("removing a middle entry is detected", not v["valid"] and v["broken_at_sequence"] == 3 and status == 409, v["broken_at_sequence"])

# Rows outside the ledger, changed with the APPLICATION role (no triggers switched off).
side = fresh("F4 side-table target", host="f4", fields={"note": "what was really received"})
results = {}
for label, statement in (
    ("the stored raw alert", f"update alerts set raw_payload = jsonb_set(raw_payload, '{{fields,note}}', '\"something else\"') where case_id='{side}'"),
    ("the verdict and risk shown on the case", f"update cases set verdict='benign', risk_score=1 where id='{side}'"),
    ("the evidence and reasoning shown on the case", f"update cases set investigation = jsonb_set(investigation, '{{investigator,rationale}}', '\"forged rationale\"') where id='{side}'"),
    ("the case status, without any approval", f"update cases set status='CONTAINMENT_APPROVED' where id='{side}'"),
):
    try:
        results[label] = sql(DB, statement, "sentinel_app")
    except Exception as e:
        results[label] = str(e).splitlines()[0]
detail = call("GET", f"/api/v1/cases/{side}")[1]
v, status, body = state(side)
note("application-role writes outside the ledger (rows changed or refusal)", results)
note("what the API now shows", {"status": detail["status"], "verdict": detail["verdict"], "risk": detail["risk_score"],
     "rationale": detail["investigation"]["investigator"]["rationale"], "note": detail["alerts"][0]["raw_payload"]["fields"]["note"]})
altered = detail["alerts"][0]["raw_payload"]["fields"]["note"] != "what was really received" or detail["status"] == "CONTAINMENT_APPROVED"
check("alterations of the data shown on the case page are detected by Verify or Replay",
      not altered or not v["valid"] or status == 409 or (body.get("policy_recheck") or {}).get("matches") is False,
      f"verify valid={v['valid']} replay={status}")
(A / "logs/tamper_side.txt").write_text(side)
save("12-tamper")
