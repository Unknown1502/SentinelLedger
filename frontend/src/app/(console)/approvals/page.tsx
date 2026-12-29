"use client";

import Link from "next/link";
import { ContainmentDraft, DecisionForm } from "@/components/Decision";
import { Empty, Gate, Severity, Status, Tag, Verdict, when } from "@/components/ui";
import { useApi } from "@/lib/api";
import type { ApprovalItem, Me } from "@/lib/types";

export default function Approvals() {
  const queue = useApi<{ items: ApprovalItem[]; total: number }>("approvals", 10_000);
  const me = useApi<Me>("me");
  const canDecide = me.data?.role === "analyst" || me.data?.role === "admin";

  return (
    <>
      <h1>Approval queue</h1>
      <p className="muted mt-2">Highest severity first. Open a case to read its evidence before deciding.</p>
      <Gate {...queue}>
        {({ items, total }) => items.length === 0 ? <div className="mt-6"><Empty>Nothing is waiting for a decision.</Empty></div> : (
          <>
            {total > items.length && (
              <p className="mt-4" role="status">
                Showing {items.length} of {total} waiting cases. The others appear here as these are decided.
              </p>
            )}
            {items.map((item) => (
              <article key={item.case_id} className="section">
                <h2><Link href={`/cases/${item.case_id}`}>{item.title}</Link></h2>
                <p className="mt-1 flex flex-wrap items-center gap-x-4">
                  <Status status={item.status} />
                  <span><Severity level={item.severity} /> severity</span>
                  <span>Verdict: <Verdict value={item.verdict} /></span>
                  {item.injection_detected && <Tag tone="threat">injection attempt</Tag>}
                  {item.degraded && <Tag>degraded</Tag>}
                  <span className="muted">waiting since {when(item.waiting_since)}</span>
                </p>
                {item.recommended_next_action && <p className="mt-2">Suggested next step: {item.recommended_next_action}</p>}
                <div className="mt-3"><ContainmentDraft actions={item.containment} approved={false} /></div>
                {canDecide && (
                  <div className="mt-4">
                    <DecisionForm caseId={item.case_id} status={item.status} hasDraft={item.containment.length > 0}
                      onDone={queue.reload} />
                  </div>
                )}
              </article>
            ))}
          </>
        )}
      </Gate>
    </>
  );
}
