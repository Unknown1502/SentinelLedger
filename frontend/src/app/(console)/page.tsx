"use client";

import { ColumnDef } from "@tanstack/react-table";
import Link from "next/link";
import { useState } from "react";
import { DataTable } from "@/components/DataTable";
import { Bar, Empty, Gate, Section, Severity, Status, Tag, Verdict, when, words } from "@/components/ui";
import { useApi } from "@/lib/api";
import type { CaseSummary, Page, ProviderHealth, QuotaHealth, Stats } from "@/lib/types";

const PAGE = 25;

const columns: ColumnDef<CaseSummary>[] = [
  { accessorKey: "title", header: "Case",
    cell: ({ row: { original: c } }) => (
      <>
        <Link href={`/cases/${c.id}`}>{c.title}</Link>
        <div className="muted">{c.host ?? "host unknown"}</div>
        {c.injection_detected && <Tag tone="threat">injection attempt</Tag>}
        {c.degraded && <Tag>degraded evidence</Tag>}
      </>
    ) },
  { accessorKey: "status", header: "Status", cell: ({ row }) => <Status status={row.original.status} /> },
  { accessorKey: "severity", header: "Severity", cell: ({ row }) => <Severity level={row.original.severity} /> },
  { accessorKey: "verdict", header: "Verdict", cell: ({ row }) => <Verdict value={row.original.verdict} /> },
  { accessorKey: "risk_score", header: "Risk", cell: ({ row }) => row.original.risk_score ?? "" },
  { accessorKey: "created_at", header: "Received", cell: ({ row }) => when(row.original.created_at) },
];

function headline(stats: Stats) {
  const waiting = stats.cases_by_status.AWAITING_APPROVAL + stats.cases_by_status.ESCALATED;
  if (waiting === 1) return "1 case is waiting for a decision.";
  if (waiting > 1) return `${waiting} cases are waiting for a decision.`;
  return "Nothing is waiting for a decision.";
}

export default function CommandCentre() {
  const [status, setStatus] = useState("");
  const [offset, setOffset] = useState(0);
  const stats = useApi<Stats>("stats", 5_000);
  const cases = useApi<Page<CaseSummary>>(
    `cases?limit=${PAGE}&offset=${offset}${status ? `&status=${status}` : ""}`, 5_000);
  const quota = useApi<QuotaHealth>("quota-health", 15_000);
  const providers = useApi<ProviderHealth>("providers/health", 15_000);

  return (
    <>
      <Gate {...stats}>
        {(s) => {
          const total = Object.values(s.cases_by_status).reduce((a, b) => a + b, 0);
          return (
            <header>
              <h1>{headline(s)}</h1>
              <p className="muted mt-2">
                {total} {total === 1 ? "case" : "cases"} recorded. {s.active_cases} still open, {s.cases_by_status.CLOSED_BENIGN} closed as
                benign, {s.cases_by_status.FAILED} failed.
                {s.cache.hit_ratio !== null &&
                  ` ${Math.round(s.cache.hit_ratio * 100)}% of evidence lookups were answered from cache.`}
              </p>
            </header>
          );
        }}
      </Gate>

      <div className="xl:grid xl:grid-cols-[minmax(0,1fr)_20rem] xl:gap-10">
        <div className="min-w-0">
          <Section title="Cases" aside={
            <select aria-label="Filter by status" value={status}
              onChange={(e) => { setStatus(e.target.value); setOffset(0); }}>
              <option value="">All statuses</option>
              {["QUEUED", "INVESTIGATING", "AWAITING_APPROVAL", "ESCALATED", "CLOSED_BENIGN",
                "CONTAINMENT_APPROVED", "FAILED"].map((s) => <option key={s} value={s}>{words(s).toLowerCase()}</option>)}
            </select>
          }>
            <Gate {...cases}>
              {(page) => (
                <>
                  <DataTable caption="Cases" columns={columns} rows={page.items}
                    empty="No cases yet. Send an alert to the ingest endpoint to open one." />
                  {page.total > PAGE && (
                    <div className="mt-3 flex items-center gap-3">
                      <button type="button" disabled={offset === 0} onClick={() => setOffset(offset - PAGE)}>Newer</button>
                      <button type="button" disabled={offset + PAGE >= page.total}
                        onClick={() => setOffset(offset + PAGE)}>Older</button>
                      <span className="muted">{offset + 1} to {Math.min(offset + PAGE, page.total)} of {page.total}</span>
                    </div>
                  )}
                </>
              )}
            </Gate>
          </Section>
        </div>

        <aside>
          <Section title="Risk of investigated cases">
            <Gate {...stats}>
              {(s) => {
                const max = Math.max(1, ...s.risk_distribution.map((b) => b.count));
                return (
                  <div className="space-y-2">
                    {s.risk_distribution.map((b) => <Bar key={b.label} label={`Score ${b.label}`} used={b.count} limit={max} />)}
                  </div>
                );
              }}
            </Gate>
          </Section>
          <Section title="Quota used today">
            <Gate {...quota}>
              {(q) => (
                <div className="space-y-2">
                  {q.providers.filter((p) => p.per_day !== null).map((p) => (
                    <Bar key={p.provider} label={p.provider} used={p.day_used} limit={p.per_day!} />
                  ))}
                </div>
              )}
            </Gate>
          </Section>
          <Section title="Providers" aside={<Link href="/providers">Details</Link>}>
            <Gate {...providers}>
              {(h) => (
                <ul>
                  {h.providers.map((p) => (
                    <li key={p.name} className="flex justify-between gap-3">
                      <span>{p.name}</span>
                      <span className={p.status === "ok" ? "tone-clear" : p.status === "unverified" ? "tone-plain" : "tone-wait"}>
                        {words(p.status)}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </Gate>
          </Section>
          <Section title="Latest ledger entries">
            <Gate {...stats}>
              {(s) => s.recent_events.length === 0 ? <Empty>No entries yet.</Empty> : (
                <ul className="space-y-2">
                  {s.recent_events.slice(0, 8).map((e) => (
                    <li key={e.entry_hash}>
                      <Link href={`/cases/${e.case_id}/ledger`}>{e.action_type}</Link>
                      <div className="muted">{e.agent_name}, {when(e.created_at)}</div>
                    </li>
                  ))}
                </ul>
              )}
            </Gate>
          </Section>
        </aside>
      </div>
    </>
  );
}
