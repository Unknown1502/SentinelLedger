export type Role = "ingest" | "viewer" | "analyst" | "admin";
export type Me = { actor: string; role: Role };

export type CaseSummary = {
  id: string; title: string; status: string; severity: string; family: string; source: string;
  host: string | null; user: string | null; rule_id: string | null; verdict: string | null;
  risk_score: number | null; degraded: boolean; injection_detected: boolean; origin: string;
  event_time: string; created_at: string; updated_at: string;
};
export type Page<T> = { items: T[]; total: number; limit: number; offset: number };

export type Evidence = {
  evidence_id: string; provider: string; indicator: string; indicator_type: string; verdict: string;
  observation: string; retrieved_at: string; degraded: boolean; degraded_reason: string | null;
  from_cache: boolean; simulated: boolean; response_digest: string;
};
export type Containment = {
  action: string; target: string; description: string; rollback: string; executed: boolean; mode: string;
};
export type Check = { id: string; passed: boolean; description: string };
export type Investigator = {
  verdict: string; confidence: string; rationale: string; cited_evidence_ids: string[];
  recommended_next_action: string; valid: boolean; model: string | null; errors: string[];
};
export type Skeptic = {
  verdict: string; blind_spots: string[]; adjusted_risk_score: number;
  injection_assessment?: "clean" | "suspected" | "unknown"; // absent on decisions made before policy version 2
  rationale: string; valid: boolean; model: string | null; errors: string[];
};
export type Investigation = {
  evidence?: Evidence[]; degraded_sources?: string[]; investigator?: Investigator; skeptic?: Skeptic;
  policy?: { auto_close: boolean; checks: Check[] }; containment?: Containment[];
  bundle?: { injection: { matches: { path: string; pattern: string }[] }; telemetry_gaps: string[];
    related_case_ids: string[]; content?: { assessment: "clean" | "suspected" | "unknown"; reasons: string[] } };
};
export type CaseDetail = CaseSummary & {
  indicators: { type: string; value: string; scope: string }[];
  investigation: Investigation;
  attempts: number;
  last_error: string | null;
  alerts: { id: string; source: string; merged: boolean; received_at: string; raw_payload?: unknown }[];
  approvals: { state: string; decision: string | null; actor: string | null; reason: string | null;
    result_status: string | null; decided_at: string | null }[];
  record_mismatches: string[];
};

export type LedgerEntry = {
  id: string; sequence_number: number; agent_name: string; action_type: string; input_digest: string;
  output_json: Record<string, unknown>; evidence_refs: string[]; latency_ms: number;
  token_cost_usd: string | null; created_at: string; previous_hash: string; entry_hash: string;
};
export type Verification = {
  valid: boolean; broken_at_sequence: number | null; expected_hash: string | null; actual_hash: string | null;
  verified_entries: number; chain_head: string; records_match: boolean; mismatches: string[];
};
export type Replay = {
  verification: Verification; timeline: LedgerEntry[];
  policy_recheck: { recorded_auto_close: boolean; recomputed_auto_close: boolean | null; matches: boolean | null;
    recorded_policy_version: number } | null;
};

export type ApprovalItem = {
  case_id: string; title: string; status: string; severity: string; verdict: string | null;
  risk_score: number | null; degraded: boolean; injection_detected: boolean; waiting_since: string;
  containment: Containment[]; recommended_next_action: string | null;
};

export type Stats = {
  cases_by_status: Record<string, number>; cases_by_severity: Record<string, number>; active_cases: number;
  risk_distribution: { label: string; count: number }[];
  cache: { lookups: number; hits: number; hit_ratio: number | null };
  recent_events: { case_id: string; sequence_number: number; agent_name: string; action_type: string;
    created_at: string; entry_hash: string }[];
};

export type Quota = {
  provider: string; windows: { limit: number; seconds: number; used: number }[]; per_day: number | null;
  day_used: number; blocked_until: string | null; circuit_open_until: string | null;
  consecutive_failures: number; last_outcome: string | null;
};
export type QuotaHealth = { mode: "live" | "sim"; providers: Quota[] };
export type ProviderHealth = {
  mode: "live" | "sim";
  providers: { name: string; status: string; configured: boolean; simulated: boolean; types: string[];
    last_outcome: string | null }[];
  models: { investigator: string | null; skeptic: string | null; simulated: boolean };
};

export type BenchmarkResults = {
  simulated: { intelligence: boolean; model: boolean };
  models: { investigator: string | null; skeptic: string | null };
  alerts: number; cases: number; ingestion_success_rate: number | null; completion_rate: number | null;
  latency_ms: { median: number | null; p95: number | null };
  provider_calls: number; cache: { hit_ratio: number | null }; quota: { breaches: number };
  citations: { valid: number; invalid: number };
  injection: { cases: number; auto_closed: number; detector_flagged: number };
  faults: { handled: boolean }[];
  hash_chain: { cases: number; verified: number };
  false_positive_rate: number | null; false_negative_rate: number | null;
  false_escalations_from_quota_limits: number; false_closures: string[];
  cost_per_investigation_usd: number | null;
  per_alert: { id: string; category: string; expected: string; status: string | null; duplicate: boolean;
    merged: boolean; degraded_reasons: string[] }[];
};
export type BenchmarkRun = {
  run_id: string; status: "RUNNING" | "COMPLETED" | "FAILED"; started_by: string; created_at: string;
  finished_at: string | null; results: BenchmarkResults | null; error: string | null;
};
