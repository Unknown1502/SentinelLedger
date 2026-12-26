# Internal Architecture Review (Phase 1 gate)

Reviewer: the implementing agent (self-review, not independent). The independent audit is Phase 11.

| # | Finding | Type | Resolution |
|---|---|---|---|
| R-01 | Two different `docs/` and `eval/` layouts were requested | contradiction | Numbered documents (Part 2) and `eval/sample_alerts.json` + `run_benchmark.py` (Part 13) win; diagrams live inside the numbered documents |
| R-02 | "Real integrations work" versus no credentials on this machine | infeasible now | Build adapters and contract tests; mark BLOCKED; verify keyless NVD and CISA KEV live |
| R-03 | VirusTotal public terms forbid this kind of workflow commercially | legal | Off by default, explicit acknowledgement required |
| R-04 | A hash chain cannot detect removal of the newest entries | design gap | Added `case_chain_heads` |
| R-05 | JSONB can change numeric representation and break hashes | design gap | Floats stored as strings |
| R-06 | A model-independent gate was not guaranteed: benign + concur alone could close a real attack | security | Added PG-06..PG-12 |
| R-07 | Benchmark data could pollute live cache and quota | integrity | `sim` namespace, simulated providers counted separately, cases tagged `benchmark` |
| R-08 | Running without a model would need a mock, forbidden in production | contradiction | Heuristic simulator only outside production; production without a model escalates everything |
| R-09 | "Multi-agent" versus deterministic triage, enrichment and policy | ambiguity | Stages are agents by contract; only two use models |
| R-10 | Extra endpoints are needed by the required pages | gap | Added replay, stats, approvals, me |
| R-11 | Hash lookups depend on a provider that is off by default | consequence | Such cases always go to a human; this is intended |
| R-12 | Ingest-only tokens should not read cases | security | `ingest` role has no read access |
| R-13 | Free-tier daily quota can be exhausted by a flood | residual | Recorded as T-03 |

**Gate result:** no unresolved blocking contradiction. Proceed to Phase 2.
