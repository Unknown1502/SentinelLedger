# 15 · Implementation Roadmap

| Phase | Deliverable | Exit condition |
|---|---|---|
| 0 | Reconnaissance | environment recorded |
| 1 | Specifications + review | review findings resolved |
| 2 | Models, migrations, triggers, checkpoints | clean migrate |
| 3 | Auth, ingestion, cases, API | TEST-001..004 |
| 4 | Quota broker, adapters, cache | TEST-005..011 |
| 5 | Ledger, verify, replay | TEST-022..025 |
| 6 | Workflow and policy gate | TEST-012..019 |
| 7 | Approvals and containment drafts | TEST-020..021 |
| 8 | Dashboard | build + TEST-026 |
| 9 | Dataset, benchmark | report generated, TEST-027 |
| 10 | Containers and README | AC-11 |
| 11 | Security audit | findings fixed or recorded |
| 12 | Full acceptance run | all AC with evidence |

Phase 5 lands before phase 6 because every node writes to the ledger.

If time runs short, cut in this order: replay view, benchmark page (keep the CLI), provider page. Never cut: policy gate, ledger, quota enforcement, tests.
