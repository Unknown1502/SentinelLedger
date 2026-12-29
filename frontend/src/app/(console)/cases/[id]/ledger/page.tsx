"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { Failure, Gate, Hash, when } from "@/components/ui";
import { api, ApiFailure, useApi } from "@/lib/api";
import type { LedgerEntry, Replay, Verification } from "@/lib/types";

export default function LedgerPage() {
  const { id } = useParams<{ id: string }>();
  const ledger = useApi<{ entries: LedgerEntry[] }>(`cases/${id}/ledger`);
  const chain = useApi<Verification>(`cases/${id}/verify-chain`);
  const [replay, setReplay] = useState<Replay | null>(null);
  const [refused, setRefused] = useState<ApiFailure | null>(null);

  async function runReplay() {
    setRefused(null);
    setReplay(null);
    try {
      setReplay(await api<Replay>(`cases/${id}/replay`));
    } catch (e) {
      setRefused(e as ApiFailure);
    }
  }

  const verify = () => { chain.reload(); ledger.reload(); };
  const brokenAt = chain.data?.broken_at_sequence ?? null;

  return (
    <>
      <h1>Decision ledger</h1>
      <p className="muted mt-2"><Link href={`/cases/${id}`}>Back to the case</Link></p>

      <div className="mt-5">
        <Gate {...chain}>
          {(v) => (
            <p className={`notice ${v.valid ? "good" : "bad"}`} role="status">
              {v.valid ? `The chain is intact. All ${v.verified_entries} entries verify from the first.`
                : `The chain is broken at entry ${v.broken_at_sequence}. ${v.verified_entries} entries before it verify.`}
              {" "}Chain head <Hash value={v.chain_head} />
            </p>
          )}
        </Gate>
        {chain.data && chain.data.valid && !chain.data.records_match && (
          <p className="notice bad mt-3" role="alert">
            The ledger verifies, but what is stored for this case no longer matches it:{" "}
            {chain.data.mismatches.join(", ")}. Trust the entries below, not the case page.
          </p>
        )}
        <div className="mt-3 flex flex-wrap gap-2">
          <button type="button" onClick={verify}>Verify again</button>
          <button type="button" onClick={runReplay}>Replay this case</button>
        </div>
        <p className="muted mt-2">
          Verification shows the stored entries agree with each other and with the recorded head. It cannot show who
          wrote them: someone with the application&apos;s database password could add entries, and someone with full
          database access could rewrite the chain. Comparing the head with a copy kept elsewhere exposes this.
        </p>
      </div>

      {refused && <div className="mt-4"><Failure error={refused} /></div>}
      {replay && (
        <p className="notice mt-4" role="status">
          Historical replay of {replay.timeline.length} stored entries. No provider and no model was called.
          {replay.policy_recheck && (replay.policy_recheck.matches === null
            ? ` The decision was made under policy version ${replay.policy_recheck.recorded_policy_version}, so it is not re-run under the current rules.`
            : replay.policy_recheck.matches
              ? " Re-running the policy on the stored inputs gives the same decision."
              : " Re-running the policy on the stored inputs gives a different decision. Treat this record as suspect.")}
        </p>
      )}

      <div className="mt-8">
        <Gate {...ledger}>
          {({ entries }) => (
            <ol className="chain">
              {entries.map((e, i) => {
                const linked = i === 0 || e.previous_hash === entries[i - 1].entry_hash;
                const broken = !linked || (brokenAt !== null && e.sequence_number >= brokenAt);
                return (
                  <li key={e.id} className={broken ? "broken" : ""}>
                    <span className="node" aria-hidden />
                    <h3>{e.sequence_number}. {e.action_type}</h3>
                    <p className="muted">
                      {e.agent_name}, {when(e.created_at)}, {e.latency_ms} ms
                      {e.token_cost_usd !== null && `, $${e.token_cost_usd}`}
                      {broken && <span className="tone-threat"> (does not verify)</span>}
                    </p>
                    <p>Follows <Hash value={e.previous_hash} /> and is sealed as <Hash value={e.entry_hash} /></p>
                    <details>
                      <summary>Recorded output and inputs</summary>
                      <p className="muted mt-2">Input digest <span className="mono">{e.input_digest}</span></p>
                      {e.evidence_refs.length > 0 && <p className="muted">Evidence <span className="mono">{e.evidence_refs.join(", ")}</span></p>}
                      <pre className="mt-2">{JSON.stringify(e.output_json, null, 2)}</pre>
                    </details>
                  </li>
                );
              })}
            </ol>
          )}
        </Gate>
      </div>
    </>
  );
}
