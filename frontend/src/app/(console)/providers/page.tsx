"use client";

import { Bar, Gate, Section, Tag, when, words } from "@/components/ui";
import { useApi } from "@/lib/api";
import type { ProviderHealth, QuotaHealth } from "@/lib/types";

export default function Providers() {
  const health = useApi<ProviderHealth>("providers/health", 10_000);
  const quota = useApi<QuotaHealth>("quota-health", 10_000);

  return (
    <>
      <h1>Providers and quota</h1>
      <p className="muted mt-2">Read from stored state. Opening this page never spends quota.</p>

      <Section title="Threat intelligence">
        <Gate {...health}>
          {(h) => (
            <div className="scroll" role="region" aria-label="Providers" tabIndex={0}>
              <table>
                <thead><tr><th scope="col">Provider</th><th scope="col">State</th><th scope="col">Looks up</th>
                  <th scope="col">Last outcome</th></tr></thead>
                <tbody>
                  {h.providers.map((p) => (
                    <tr key={p.name}>
                      <th scope="row">{p.name} {p.simulated && <Tag>SIMULATED</Tag>}</th>
                      <td className={p.status === "ok" ? "tone-clear" : p.status === "unverified" ? "tone-plain" : "tone-wait"}>
                        {words(p.status)}
                      </td>
                      <td>{p.types.join(", ")}</td>
                      <td>{words(p.last_outcome)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Gate>
      </Section>

      <Section title="Quota">
        <Gate {...quota}>
          {(q) => (
            <div className="grid gap-x-10 gap-y-6 md:grid-cols-2">
              {q.providers.map((p) => (
                <div key={p.provider}>
                  <h3>{p.provider}</h3>
                  {p.per_day !== null && <Bar label="Today" used={p.day_used} limit={p.per_day} />}
                  {p.windows.map((w) => <Bar key={w.seconds} label={`Last ${w.seconds} seconds`} used={w.used} limit={w.limit} />)}
                  {p.per_day === null && p.windows.length === 0 && <p className="muted">No limit configured.</p>}
                  {p.blocked_until && <p className="tone-wait">Blocked by the provider until {when(p.blocked_until)}</p>}
                  {p.circuit_open_until && <p className="tone-threat">Circuit open until {when(p.circuit_open_until)}</p>}
                </div>
              ))}
            </div>
          )}
        </Gate>
      </Section>

      <Section title="Models">
        <Gate {...health}>
          {(h) => (
            <dl className="facts">
              <div><dt>Investigator</dt><dd>{h.models.investigator ?? "none configured: every case goes to an analyst"}</dd></div>
              <div><dt>Skeptic</dt><dd>{h.models.skeptic ?? "none configured"}</dd></div>
            </dl>
          )}
        </Gate>
      </Section>
    </>
  );
}
