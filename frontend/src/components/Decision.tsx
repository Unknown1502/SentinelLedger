"use client";

import { useRef, useState } from "react";
import { api, ApiFailure } from "@/lib/api";
import { Failure } from "./ui";

const ACTIONS = {
  approve_containment: { label: "Approve containment", after: "Records your approval of the drafted actions. Nothing is executed by SentinelLedger." },
  override_benign: { label: "Close as benign", after: "Closes the case and records that the alert was a false positive." },
  escalate: { label: "Escalate", after: "Keeps the case open for a second decision." },
} as const;
type Action = keyof typeof ACTIONS;

const ALLOWED: Record<string, Action[]> = {
  AWAITING_APPROVAL: ["approve_containment", "override_benign", "escalate"],
  ESCALATED: ["approve_containment", "override_benign"],
  FAILED: ["escalate"],
};

export function DecisionForm({ caseId, status, hasDraft, onDone }: {
  caseId: string; status: string; hasDraft: boolean; onDone: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [reason, setReason] = useState("");
  const [action, setAction] = useState<Action | null>(null);
  const [error, setError] = useState<ApiFailure | null>(null);
  const [busy, setBusy] = useState(false);
  const actions = (ALLOWED[status] ?? []).filter((a) => a !== "approve_containment" || hasDraft);
  if (actions.length === 0) return null;
  const tooShort = reason.trim().length < 10;

  async function confirm() {
    if (!action) return;
    setBusy(true);
    setError(null);
    try {
      await api(`cases/${caseId}/approve`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ decision: action, reason: reason.trim() }),
      });
      setReason("");
    } catch (e) {
      setError(e as ApiFailure);
    } finally {
      setBusy(false);
      dialog.current?.close();
      onDone();
    }
  }

  return (
    <div>
      <label htmlFor={`reason-${caseId}`}>Reason for your decision</label>
      <textarea id={`reason-${caseId}`} value={reason} minLength={10} maxLength={2000} required
        onChange={(e) => setReason(e.target.value)} />
      <p className="muted">At least 10 characters. It is written to the ledger with your name.</p>
      <div className="mt-2 flex flex-wrap gap-2">
        {actions.map((a) => (
          <button key={a} type="button" disabled={tooShort}
            onClick={() => { setAction(a); dialog.current?.showModal(); }}>
            {ACTIONS[a].label}
          </button>
        ))}
      </div>
      {error && <div className="mt-3"><Failure error={error} /></div>}
      <dialog ref={dialog} aria-labelledby={`confirm-${caseId}`} onClose={() => setAction(null)}>
        {action && (
          <>
            <h3 id={`confirm-${caseId}`}>{ACTIONS[action].label}?</h3>
            <p className="mt-2">{ACTIONS[action].after}</p>
            <div className="mt-4 flex justify-end gap-2">
              <button type="button" onClick={() => dialog.current?.close()}>Cancel</button>
              <button type="button" className="primary" disabled={busy} onClick={confirm}>{ACTIONS[action].label}</button>
            </div>
          </>
        )}
      </dialog>
    </div>
  );
}

export function ContainmentDraft({ actions, approved }: {
  actions: { action: string; target: string; description: string; rollback: string }[]; approved: boolean;
}) {
  if (actions.length === 0) return <p className="muted">No containment actions were drafted for this case.</p>;
  return (
    <>
      <p className="notice">
        {approved ? "Approved by an analyst. " : "Recommendation only. "}Nothing has been executed.
      </p>
      <ul className="mt-3 space-y-3">
        {actions.map((a) => (
          <li key={`${a.action}-${a.target}`}>
            <p>{a.description}</p>
            <p className="muted">To undo: {a.rollback}</p>
          </li>
        ))}
      </ul>
    </>
  );
}
