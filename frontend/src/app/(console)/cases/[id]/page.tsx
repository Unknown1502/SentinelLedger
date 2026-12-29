"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { ContainmentDraft, DecisionForm } from "@/components/Decision";
import { Empty, Gate, Section, Severity, Status, Tag, Verdict, when, words } from "@/components/ui";
import { useApi } from "@/lib/api";
import type { CaseDetail, Me } from "@/lib/types";

export default function CasePage() {
  const { id } = useParams<{ id: string }>();
  const found = useApi<CaseDetail>(`cases/${id}`, 5_000);
  const me = useApi<Me>("me");
  const canDecide = me.data?.role === "analyst" || me.data?.role === "admin";

  return (
    <Gate {...found}>
      {(c) => {
        const inv = c.investigation;
        const failed = inv.policy?.checks.filter((x) => !x.passed) ?? [];
        return (
          <>
            <header>
              <h1>{c.title}</h1>
              <p className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1">
                <Status status={c.status} />
                <span><Severity level={c.severity} /> severity</span>
                {c.risk_score !== null && <span>Risk {c.risk_score} of 100</span>}
                {c.injection_detected && <Tag tone="threat">injection attempt</Tag>}
                {c.degraded && <Tag>degraded</Tag>}
                <Link href={`/cases/${c.id}/ledger`}>Ledger and replay</Link>
              </p>
              {c.record_mismatches.length > 0 && (
                <p className="notice bad mt-3" role="alert">
                  Do not rely on this page. What is stored for this case no longer matches its ledger:{" "}
                  {c.record_mismatches.join(", ")}. The <Link href={`/cases/${c.id}/ledger`}>ledger</Link> shows what
                  was recorded.
                </p>
              )}
              {c.last_error && <p className="notice bad mt-3">Last attempt failed: {c.last_error}. Attempts: {c.attempts}.</p>}
            </header>

            <dl className="facts mt-6">
              {[["Source", c.source], ["Family", words(c.family)], ["Host", c.host ?? "missing"],
                ["User", c.user ?? "missing"], ["Rule", c.rule_id ?? "missing"], ["Event time", when(c.event_time)],
                ["Alerts received", String(c.alerts.length)]].map(([k, v]) => (
                <div key={k}><dt>{k}</dt><dd>{v}</dd></div>
              ))}
            </dl>

            {inv.policy && (
              <Section title={inv.policy.auto_close ? "Why it was closed" : "Why it was not closed automatically"}>
                <ul>
                  {(inv.policy.auto_close ? inv.policy.checks : failed).map((x) => (
                    <li key={x.id} className="flex gap-3">
                      <span className="mono muted">{x.id}</span>
                      <span>{x.passed ? "Met: " : "Not met: "}{x.description}</span>
                    </li>
                  ))}
                </ul>
                {inv.bundle?.content && inv.bundle.content.assessment !== "clean" && (
                  <p className="muted mt-3">
                    Alert content is {inv.bundle.content.assessment}: {inv.bundle.content.reasons.join("; ")}.
                  </p>
                )}
              </Section>
            )}

            <div className="lg:grid lg:grid-cols-2 lg:gap-10">
              <Section title="Investigator">
                {!inv.investigator ? <Empty>Not run yet.</Empty> : (
                  <>
                    <p><strong><Verdict value={inv.investigator.verdict} /></strong>, confidence{" "}
                      {Math.round(Number(inv.investigator.confidence) * 100)}%
                      {!inv.investigator.valid && <> <Tag>no usable model answer</Tag></>}</p>
                    <p className="mt-2">{inv.investigator.rationale}</p>
                    <p className="mt-2">Suggested next step: {inv.investigator.recommended_next_action}</p>
                    <p className="muted mt-2">
                      Cites: {inv.investigator.cited_evidence_ids.join(", ") || "no evidence"}. Model: {inv.investigator.model ?? "none"}.
                    </p>
                  </>
                )}
              </Section>
              <Section title="Skeptic">
                {!inv.skeptic ? <Empty>Not run yet.</Empty> : (
                  <>
                    <p><strong><Verdict value={inv.skeptic.verdict} /></strong>
                      {inv.skeptic.injection_assessment === "suspected" && <> <Tag tone="threat">sees injection</Tag></>}
                      {inv.skeptic.injection_assessment === "unknown" && <> <Tag>cannot rule out manipulation</Tag></>}
                      {!inv.skeptic.valid && <> <Tag>no usable model answer</Tag></>}</p>
                    <p className="mt-2">{inv.skeptic.rationale}</p>
                    {inv.skeptic.blind_spots.length > 0 && (
                      <ul className="mt-2 list-disc pl-5">{inv.skeptic.blind_spots.map((b) => <li key={b}>{b}</li>)}</ul>
                    )}
                    <p className="muted mt-2">Model: {inv.skeptic.model ?? "none"}.</p>
                  </>
                )}
              </Section>
            </div>

            <Section title="Evidence">
              {!inv.evidence?.length ? <Empty>No external indicators were looked up.</Empty> : (
                <div className="scroll" role="region" aria-label="Evidence" tabIndex={0}>
                  <table>
                    <thead><tr><th scope="col">Provider</th><th scope="col">Indicator</th><th scope="col">Result</th>
                      <th scope="col">Observation</th><th scope="col">Evidence id</th></tr></thead>
                    <tbody>
                      {inv.evidence.map((e) => (
                        <tr key={`${e.evidence_id}-${e.retrieved_at}`}>
                          <td>{e.provider}<div>
                            {e.simulated && <Tag>SIMULATED</Tag>}{e.from_cache && <Tag tone="plain">cached</Tag>}
                            {e.degraded && <Tag tone="threat">{words(e.degraded_reason)}</Tag>}</div></td>
                          <td className="mono">{e.indicator}</td>
                          <td><Verdict value={e.verdict} /></td>
                          <td>{e.observation}<div className="muted">{when(e.retrieved_at)}</div></td>
                          <td className="mono">{e.evidence_id}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
              {c.indicators.length > 0 && (
                <p className="muted mt-3">Indicators found: {c.indicators.map((i) =>
                  `${i.value}${i.scope === "internal" ? " (internal, never sent out)" : ""}`).join(", ")}</p>
              )}
              {inv.bundle?.injection.matches.length ? (
                <p className="muted mt-2">Injection patterns: {inv.bundle.injection.matches.map((m) =>
                  `${words(m.pattern)} in ${m.path}`).join(", ")}</p>
              ) : null}
            </Section>

            <Section title="Containment">
              <ContainmentDraft actions={inv.containment ?? []} approved={c.status === "CONTAINMENT_APPROVED"} />
            </Section>

            <Section title="Decision">
              {c.approvals.filter((a) => a.state === "DECIDED").map((a) => (
                <p key={`${a.decided_at}`} className="mb-2">
                  <strong>{a.actor}</strong> chose to {words(a.decision)} on {when(a.decided_at)}: {a.reason}
                </p>
              ))}
              {canDecide ? (
                <DecisionForm caseId={c.id} status={c.status} hasDraft={!!inv.containment?.length} onDone={found.reload} />
              ) : <Empty>Only analyst and admin tokens can record a decision.</Empty>}
            </Section>

            <Section title="Received alerts">
              {c.alerts.map((a) => (
                <details key={a.id} className="mb-2">
                  <summary>{a.source} alert received {when(a.received_at)}{a.merged && " (merged)"}</summary>
                  {a.raw_payload !== undefined
                    ? <pre className="mt-2">{JSON.stringify(a.raw_payload, null, 2)}</pre>
                    : <p className="muted mt-2">The raw payload is shown to analyst and admin tokens only.</p>}
                </details>
              ))}
            </Section>
          </>
        );
      }}
    </Gate>
  );
}
