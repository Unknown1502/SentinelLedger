# 04 · System Architecture

## Components
| Component | Module | Responsibility |
|---|---|---|
| API | `app/api` | Authentication, validation, rate limiting, responses |
| Ingestion | `app/services/ingestion.py`, `adapters.py`, `ioc.py` | Adapt, normalise, extract IOCs, idempotency, dedup |
| Worker | `app/services/worker.py` | Claim queued cases (`FOR UPDATE SKIP LOCKED`), run the graph, retry |
| Orchestrator | `app/agents/graph.py` | Five-node LangGraph with PostgreSQL checkpoints |
| Quota broker | `app/broker` | Only path to providers: cache, limits, retry, breaker |
| Model client | `app/services/llm.py` | Provider-neutral JSON completion |
| Policy gate | `app/agents/policy_gate.py` | Pure function, no I/O, no model |
| Ledger | `app/ledger` | Canonical serialisation, append, verify, replay |
| Approvals | `app/services/approvals.py` | Role-checked state transitions |
| Dashboard | `frontend/` | Server-side proxy to the API; holds token in an httpOnly cookie |

## System diagram
```mermaid
flowchart TD
  SRC[Alert sources: Wazuh / Sigma / JSON] -->|bearer token| GW[API gateway: auth, size limit, rate limit]
  GW --> ING[Ingestion service]
  ING --> NORM[Normalisation + IOC extraction]
  NORM --> CASE[Case management]
  CASE --> DB[(PostgreSQL)]
  W[Worker] -->|claim QUEUED| DB
  W --> ORCH
  subgraph ORCH[LangGraph orchestrator]
    A1[1 Triage] --> A2[2 Enrichment] --> A3[3 Investigator] --> A4[4 Skeptic] --> A5[5 Policy gate]
  end
  ORCH -->|checkpoints| DB
  A2 --> QB[Quota broker]
  QB <--> CACHE[(ioc_cache)]
  QB <--> QS[(api_quota_state + provider_request_logs)]
  QB --> P1[AbuseIPDB]
  QB --> P2[VulnCheck KEV / C2 / NVD2]
  QB --> P3[NVD]
  QB --> P4[CISA KEV]
  QB --> P5[VirusTotal - off by default]
  A3 --> LLM[Model endpoint - no tools]
  A4 --> LLM2[Model endpoint - may differ]
  A5 -->|all checks pass| CLOSE[CLOSED_BENIGN]
  A5 -->|otherwise| APPR[AWAITING_APPROVAL + dry-run draft]
  APPR --> HUM[Analyst decision]
  ORCH --> LED[Append-only ledger]
  HUM --> LED
  LED --> VER[Verify + replay]
  VER --> UI[SOC dashboard]
  CASE --> UI
  BENCH[Benchmark runner: simulated providers] --> ING
  ORCH --> OBS[JSON logs + metrics]
```

## Agent execution sequence
```mermaid
sequenceDiagram
  participant W as Worker
  participant G as Graph
  participant B as Quota broker
  participant M as Model
  participant L as Ledger
  W->>G: run(case_id, thread_id)
  G->>L: triage.completed
  G->>B: lookup(provider, indicator) x N
  B-->>G: evidence or degraded record
  G->>L: enrichment.completed (evidence snapshot)
  G->>M: investigator prompt (trusted system + untrusted data)
  M-->>G: JSON
  G->>G: schema + evidence-id validation (1 retry)
  G->>L: investigation.completed
  G->>M: skeptic prompt (alert, evidence, verdict)
  M-->>G: JSON
  G->>L: skeptic.completed
  G->>G: policy_gate(state) - pure function
  G->>L: policy.decided
  G-->>W: final status
```

## Alert and case lifecycle
```mermaid
stateDiagram-v2
  [*] --> QUEUED: accepted alert
  QUEUED --> INVESTIGATING: worker claim
  INVESTIGATING --> QUEUED: transient failure (attempts < 3)
  INVESTIGATING --> FAILED: attempts exhausted
  INVESTIGATING --> CLOSED_BENIGN: all policy checks pass
  INVESTIGATING --> AWAITING_APPROVAL: any check fails
  AWAITING_APPROVAL --> CONTAINMENT_APPROVED: approve_containment
  AWAITING_APPROVAL --> CLOSED_BENIGN: override_benign
  AWAITING_APPROVAL --> ESCALATED: escalate
  ESCALATED --> CONTAINMENT_APPROVED: approve_containment
  ESCALATED --> CLOSED_BENIGN: override_benign
  FAILED --> ESCALATED: escalate
```

## Failure behaviour
| Failure | Result |
|---|---|
| Provider timeout, 5xx, 429, auth error | Degraded evidence; case cannot auto-close |
| Model unavailable or invalid twice | Verdict recorded as unavailable; case goes to approval |
| Worker crash | Lease expires; another claim resumes from the checkpoint |
| Database unavailable | Ingestion returns 503; `/readyz` fails |

## Trade-offs
- One process runs API and worker: simple to deploy; scale out by running more instances, which is safe because claims, quotas and ledger writes are serialised in PostgreSQL.
- Approval is an explicit database state machine, not a paused graph: easier to authorise, test and audit (ADR-002).
