"use client";

import { Check, CircleDashed, Clock, TriangleAlert, ShieldAlert, X } from "lucide-react";
import type { ApiFailure } from "@/lib/api";

const STATUS: Record<string, [string, string, typeof Clock]> = {
  QUEUED: ["Queued", "tone-plain", CircleDashed],
  INVESTIGATING: ["Investigating", "tone-plain", CircleDashed],
  AWAITING_APPROVAL: ["Needs a decision", "tone-wait", Clock],
  ESCALATED: ["Escalated", "tone-threat", ShieldAlert],
  CLOSED_BENIGN: ["Closed as benign", "tone-clear", Check],
  CONTAINMENT_APPROVED: ["Containment approved", "tone-threat", ShieldAlert],
  FAILED: ["Failed", "tone-threat", X],
};

export function Status({ status }: { status: string }) {
  const [label, tone, Icon] = STATUS[status] ?? [status, "tone-plain", CircleDashed];
  return <span className={`status ${tone}`}><Icon size={15} aria-hidden />{label}</span>;
}

const SEVERITY: Record<string, string> = {
  critical: "tone-threat", high: "tone-threat", medium: "tone-wait", low: "tone-plain",
};
export const Severity = ({ level }: { level: string }) => <span className={SEVERITY[level] ?? ""}>{level}</span>;

export const words = (value: string | null | undefined) => (value ? value.replaceAll("_", " ") : "not yet");

const VERDICT: Record<string, string> = {
  confirmed_threat: "tone-threat", malicious: "tone-threat", suspicious: "tone-wait", challenge: "tone-wait",
  benign: "tone-clear", clean: "tone-clear", concur: "tone-clear",
};
export const Verdict = ({ value }: { value: string | null | undefined }) => (
  <span className={VERDICT[value ?? ""] ?? "tone-plain"}>{words(value)}</span>
);

export const Tag = ({ tone = "wait", children }: { tone?: string; children: React.ReactNode }) => (
  <span className={`tag tone-${tone}`}>{children}</span>
);

export const when = (iso: string | null) =>
  iso ? new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "medium" }) : "not yet";

export const Hash = ({ value }: { value: string }) => (
  <span className="mono" title={value}>{value.slice(0, 16)}</span>
);

export function Section({ title, aside, children }: { title: string; aside?: React.ReactNode; children: React.ReactNode }) {
  return (
    <section className="section" aria-label={title}>
      <header><h2>{title}</h2>{aside}</header>
      {children}
    </section>
  );
}

export function Failure({ error }: { error: ApiFailure }) {
  return (
    <div role="alert" className="notice bad">
      <TriangleAlert size={16} aria-hidden className="mr-2 inline" />
      {error.message}
      {error.requestId && <span className="muted"> Request id <span className="mono">{error.requestId}</span></span>}
    </div>
  );
}

/** Loading and error states for one request. Stale data stays on screen under an error. */
export function Gate<T>({ data, error, loading, children }: {
  data: T | null; error: ApiFailure | null; loading: boolean; children: (data: T) => React.ReactNode;
}) {
  return (
    <>
      {error && <Failure error={error} />}
      {data ? children(data) : loading && !error ? <p role="status" className="muted">Loading</p> : null}
    </>
  );
}

export const Empty = ({ children }: { children: React.ReactNode }) => <p className="muted">{children}</p>;

/** A proportion drawn with SVG attributes, which the content security policy allows. */
export function Bar({ used, limit, label }: { used: number; limit: number; label: string }) {
  const share = limit > 0 ? Math.min(100, (used / limit) * 100) : 0;
  return (
    <div>
      <div className="flex justify-between gap-4">
        <span>{label}</span>
        <span className="muted">{used} of {limit}</span>
      </div>
      <svg width="100%" height="6" role="img" aria-label={`${label}: ${used} of ${limit} used`}>
        <rect width="100%" height="6" fill="var(--color-rule)" />
        <rect width={`${share}%`} height="6" fill={share >= 80 ? "var(--color-wait)" : "var(--color-faded)"} />
      </svg>
    </div>
  );
}
