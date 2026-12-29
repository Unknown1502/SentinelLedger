"""Retest of F1 on the fixed build: application-role rewrites, one fresh case each, then a false-alarm scan."""
import sys, time
from common import A, alert, call, check, note, save, send, settle, sql

DB = sys.argv[1]


def state(cid):
    v = call("GET", f"/api/v1/cases/{cid}/verify-chain")[1]
    detail = call("GET", f"/api/v1/cases/{cid}")[1]
    return v, detail


def scan():
    ids = [str(r[0]) for r in sql(DB, "select id from cases order by created_at")]
    flagged = {}
    for cid in ids:
        v = call("GET", f"/api/v1/cases/{cid}/verify-chain")[1]
        if not v["records_match"]:
            flagged[cid] = (v["valid"], v["mismatches"])
        time.sleep(0.27)  # stay under the per-token rate limit
    return len(ids), flagged


total, before = scan()
note(f"{DB}: scan of every existing case before new tampering", f"{total} cases, {len(before)} flagged: {before}")
if len(sys.argv) > 2:  # tamper as the application role (no triggers switched off)
    for label, statement, expected in (
        ("stored raw alert", "update alerts set raw_payload = jsonb_set(raw_payload, '{title}', '\"forged\"') where case_id=%s", "original alert"),
        ("verdict and risk", "update cases set verdict='benign', risk_score=1 where id=%s", "verdict or risk"),
        ("reasoning", "update cases set investigation = jsonb_set(investigation, '{investigator,rationale}', '\"forged\"') where id=%s", "investigation record"),
        ("status without approval", "update cases set status='CONTAINMENT_APPROVED' where id=%s", "status"),
    ):
        cid = send(alert(f"Retest {label} {time.time():.0f}", host=f"rt-{expected[:3]}"))[1]["case_id"]
        settle(cid)
        clean = state(cid)[0]
        changed = sql(DB, statement, "sentinel_app", (cid,))
        v, detail = state(cid)
        check(f"rewritten {label} is reported",
              clean["records_match"] and changed == 1 and v["valid"] and not v["records_match"]
              and expected in v["mismatches"] and expected in detail["record_mismatches"],
              f"before={clean['records_match']} rows={changed} valid={v['valid']} mismatches={v['mismatches']}")
        (A / "logs" / f"retest_{expected.split()[0]}.txt").write_text(cid)
save(f"29-retest-f1-{DB}")
