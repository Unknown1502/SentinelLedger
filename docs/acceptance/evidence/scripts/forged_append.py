"""Limit of the F1 fix: whoever holds the application's database role can APPEND a well-formed entry."""
import asyncio, sys, uuid
from datetime import datetime, timezone
A_DIR = __file__.rsplit("scripts", 1)[0]
sys.path.insert(0, A_DIR + "src/backend")
from sqlalchemy import select
from app.cases import consistency
from app.db.models import ApprovalRequest, Case
from app.db.session import make_engine, make_sessionmaker
from app.ledger import service as ledger


async def main():
    pw = open(A_DIR + "app.pw").read().strip()
    engine = make_engine(f"postgresql+asyncpg://sentinel_app:{pw}@127.0.0.1:55433/sentinel_hard")
    db = make_sessionmaker(engine)
    async with db() as s, s.begin():
        request = await s.scalar(select(ApprovalRequest).where(ApprovalRequest.state == "PENDING").limit(1))
        case = await s.get(Case, request.case_id)
        await ledger.append(s, case.id, agent_name="human:ana", action_type="approval.approve_containment", input_data={},
                            output={"decision": "approve_containment", "actor": "ana", "reason": "forged by the database role",
                                    "status": "CONTAINMENT_APPROVED"})
        request.state, request.decision, request.actor, request.actor_role = "DECIDED", "approve_containment", "ana", "analyst"
        request.reason, request.result_status = "forged by the database role", "CONTAINMENT_APPROVED"
        request.decided_at, case.status = datetime.now(timezone.utc), "CONTAINMENT_APPROVED"
        cid = case.id
    async with db() as s, s.begin():
        result = await consistency.check(s, cid)
    print(f"case {cid}: forged approval appended with role sentinel_app -> valid={result['valid']} "
          f"records_match={result['records_match']} mismatches={result['mismatches']}")
    await engine.dispose()


asyncio.run(main(), loop_factory=asyncio.SelectorEventLoop)
