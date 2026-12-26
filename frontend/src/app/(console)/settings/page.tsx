"use client";

import { signOut } from "@/components/Shell";
import { Gate, Section } from "@/components/ui";
import { useApi } from "@/lib/api";
import type { Me, ProviderHealth } from "@/lib/types";

export default function SystemSettings() {
  const me = useApi<Me>("me");
  const ready = useApi<{ status: string; version: string }>("readyz", 10_000);
  const health = useApi<ProviderHealth>("providers/health");

  return (
    <>
      <h1>Settings and system health</h1>
      <p className="muted mt-2">Configuration comes from environment variables on the server and is not editable here.</p>

      <Section title="This session">
        <Gate {...me}>
          {(m) => (
            <dl className="facts">
              <div><dt>Signed in as</dt><dd>{m.actor}</dd></div>
              <div><dt>Role</dt><dd>{m.role}</dd></div>
            </dl>
          )}
        </Gate>
        <button type="button" className="mt-3" onClick={signOut}>Sign out</button>
      </Section>

      <Section title="Service">
        <Gate {...ready}>
          {(r) => (
            <dl className="facts">
              <div><dt>API</dt><dd className="tone-clear">{r.status}, version {r.version}</dd></div>
              <div><dt>Database schema</dt><dd>current</dd></div>
              <div><dt>Intelligence mode</dt><dd>{health.data?.mode === "sim" ? "simulated" : health.data ? "live" : "unknown"}</dd></div>
              <div><dt>Model</dt><dd>{health.data?.models.investigator ?? "none configured"}</dd></div>
            </dl>
          )}
        </Gate>
      </Section>

      <Section title="Data notices">
        <p>This product uses data from the NVD API but is not endorsed or certified by the NVD.</p>
        <p className="muted mt-2">
          The VirusTotal public API may not be used in commercial products or in workflows that contribute no new
          files. It stays off unless an operator acknowledges those terms.
        </p>
      </Section>
    </>
  );
}
