"""Retest of F2 on the fixed build: kill the API mid-investigation, time the recovery; then a slow live one."""
import json, subprocess, sys, time
from common import A, alert, call, check, note, now, save, send, settle, sql
DB = "sentinel_hard"
MODE = A / "model_mode.txt"
ENV = [f"DATABASE_URL=postgresql+asyncpg://sentinel_app:{(A / 'app.pw').read_text()}@127.0.0.1:55433/{DB}",
       "LLM_PROVIDER=openai_compatible", "LLM_BASE_URL=http://127.0.0.1:8099/v1", "INVESTIGATOR_MODEL=fake-A"]


def stack(*args):
    subprocess.run([sys.executable, str(A / "scripts/stack.py"), *args], check=True)


def start(log):
    stack("start", "api", "--log", log, *ENV)
    for _ in range(60):
        try:
            if call("GET", "/readyz")[0] == 200:
                return
        except OSError:
            pass
        time.sleep(0.5)
    raise RuntimeError("api did not become ready")


def row(cid):
    return sql(DB, "select status, attempts, extract(epoch from lease_until - now())::int from cases where id=%s", params=(cid,))[0]


def ledger(cid):
    return [r[0] for r in sql(DB, "select action_type from ledger_entries where case_id=%s order by sequence_number", params=(cid,))]


MODE.write_text("slow:30")
start("30-api-crash-retest")
cid = send(alert(f"R2 killed during investigation {time.time():.0f}", host="r2"))[1]["case_id"]
time.sleep(5)
note("before the kill: status, attempts, lease seconds left", row(cid))
before = ledger(cid)
stack("stop", "api")
killed = time.time()
MODE.write_text("ok")
start("30-api-crash-retest")
note("just after restart: status, attempts, lease seconds left", row(cid))
case = settle(cid, timeout=300)
recovery = time.time() - killed
after = ledger(cid)
check("an interrupted investigation is finished within 100s of the kill, not 15 minutes",
      recovery <= 100 and case["status"] == "AWAITING_APPROVAL", f"{recovery:.0f}s, {case['status']}, attempts={row(cid)[1]}")
check("finished stages were not repeated and the chain verifies",
      after[:len(before)] == before and len(after) == len(set(after)) and call("GET", f"/api/v1/cases/{cid}/verify-chain")[1]["valid"],
      f"before={before} after={after}")

# A live investigation longer than one lease (two 55s model calls) must not be taken by the second worker.
MODE.write_text("slow:55")
started = time.time()
cid = send(alert(f"R3 slower than one lease {time.time():.0f}", host="r3"))[1]["case_id"]
samples = []
while row(cid)[0] in ("QUEUED", "INVESTIGATING"):
    samples.append((round(time.time() - started), *row(cid)))
    time.sleep(10)
case = settle(cid, timeout=60)
took = time.time() - started
runs = sql(DB, "select node, count(*) from agent_execution_runs where case_id=%s group by 1 order by 1", params=(cid,))
note("samples (elapsed s, status, attempts, lease seconds left)", samples)
check("a live 110s investigation keeps its lease and runs once",
      took > 90 and row(cid)[1] == 1 and all(n == 1 for _, n in runs) and case["status"] == "AWAITING_APPROVAL",
      f"{took:.0f}s attempts={row(cid)[1]} runs={runs}")
MODE.write_text("ok")
stack("stop", "api")
save("30-retest-f2")
