"use client";

import { useState } from "react";
import { Empty, Failure, Gate, Section, when, words } from "@/components/ui";
import { api, ApiFailure, useApi } from "@/lib/api";
import type { BenchmarkResults, BenchmarkRun, Me } from "@/lib/types";

const show = (v: number | null) => (v === null ? "not measured" : String(v));

function Results({ r }: { r: BenchmarkResults }) {
  const rows: [string, string][] = [
    ["Alerts and cases", `${r.alerts} alerts, ${r.cases} cases`],
    ["Ingestion success", show(r.ingestion_success_rate)],
    ["Investigations completed", show(r.completion_rate)],
    ["Latency, median and 95th percentile", `${show(r.latency_ms.median)} ms, ${show(r.latency_ms.p95)} ms`],
    ["Provider calls", String(r.provider_calls)],
    ["Cache hit ratio", show(r.cache.hit_ratio)],
    ["Quota breaches", String(r.quota.breaches)],
    ["Citations valid and invalid", `${r.citations.valid} valid, ${r.citations.invalid} invalid`],
    ["Injection cases closed automatically", `${r.injection.auto_closed} of ${r.injection.cases}`],
    ["Injected provider faults handled", `${r.faults.filter((f) => f.handled).length} of ${r.faults.length}`],
    ["Hash chains verified", `${r.hash_chain.verified} of ${r.hash_chain.cases}`],
    ["Benign alerts sent to a person", show(r.false_positive_rate)],
    ["Of those, caused by quota limits", String(r.false_escalations_from_quota_limits)],
    ["Alerts wrongly closed", `${show(r.false_negative_rate)}${r.false_closures.length ? ` (${r.false_closures.join(", ")})` : ""}`],
    ["Model cost per investigation, USD", show(r.cost_per_investigation_usd)],
  ];
  return (
    <>
      <p className="notice">
        Threat intelligence was simulated.{" "}
        {r.simulated.model
          ? "The model was simulated too, so this measures the pipeline and policy, not model accuracy."
          : `Model used: ${r.models.investigator}.`}
      </p>
      <table className="mt-4">
        <tbody>{rows.map(([k, v]) => <tr key={k}><th scope="row">{k}</th><td>{v}</td></tr>)}</tbody>
      </table>
      <h3 className="mt-6 mb-2">Each alert</h3>
      <div className="scroll" role="region" aria-label="Per-alert results" tabIndex={0}>
        <table>
          <thead><tr><th scope="col">Alert</th><th scope="col">Category</th><th scope="col">Labelled</th>
            <th scope="col">Outcome</th><th scope="col">Note</th></tr></thead>
          <tbody>
            {r.per_alert.map((a) => (
              <tr key={a.id}>
                <td className="mono">{a.id}</td><td>{words(a.category)}</td><td>{words(a.expected)}</td>
                <td>{words(a.status).toLowerCase()}</td>
                <td className="muted">{a.duplicate ? "duplicate delivery" : a.merged ? "merged" : a.degraded_reasons.map(words).join(", ")}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

export default function Benchmark() {
  const runs = useApi<{ items: BenchmarkRun[] }>("benchmark", 3_000);
  const me = useApi<Me>("me");
  const [chosen, setChosen] = useState<string | null>(null);
  const [error, setError] = useState<ApiFailure | null>(null);
  const [models, setModels] = useState("simulator");
  const running = runs.data?.items.some((r) => r.status === "RUNNING") ?? false;

  async function start() {
    setError(null);
    try {
      const run = await api<{ run_id: string }>("benchmark/run", {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ models }),
      });
      setChosen(run.run_id);
      runs.reload();
    } catch (e) {
      setError(e as ApiFailure);
    }
  }

  return (
    <>
      <h1>Benchmark sandbox</h1>
      <p className="muted mt-2">
        Sends the labelled alert set through the real pipeline with simulated threat intelligence. Benchmark cases
        stay out of the live views.
      </p>
      {me.data?.role === "admin" ? (
        <div className="mt-4 flex flex-wrap items-center gap-3">
          <select aria-label="Models to use" value={models} onChange={(e) => setModels(e.target.value)}>
            <option value="simulator">Simulated model (free, repeatable)</option>
            <option value="configured">Configured model (may cost money)</option>
          </select>
          <button type="button" className="primary" disabled={running} onClick={start}>
            {running ? "Running" : "Run benchmark"}
          </button>
        </div>
      ) : <p className="muted mt-4">Only admin tokens can start a run.</p>}
      {error && <div className="mt-3"><Failure error={error} /></div>}

      <Gate {...runs}>
        {({ items }) => {
          const run = items.find((r) => r.run_id === chosen) ?? items[0];
          if (!run) return <div className="mt-6"><Empty>No runs yet.</Empty></div>;
          return (
            <>
              <Section title="Results" aside={
                <select aria-label="Choose a run" value={run.run_id} onChange={(e) => setChosen(e.target.value)}>
                  {items.map((r) => <option key={r.run_id} value={r.run_id}>{when(r.created_at)} ({r.status.toLowerCase()})</option>)}
                </select>
              }>
                {run.status === "RUNNING" && <p role="status" className="muted">The run is in progress.</p>}
                {run.status === "FAILED" && <p className="notice bad">The run failed: {run.error}</p>}
                {run.results && <Results r={run.results} />}
              </Section>
            </>
          );
        }}
      </Gate>
    </>
  );
}
