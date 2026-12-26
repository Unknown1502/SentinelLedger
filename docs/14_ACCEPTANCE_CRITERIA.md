# 14 · Acceptance Criteria

| AC | Criterion | Evidence |
|---|---|---|
| AC-01 | Clean database migrates to head | command output |
| AC-02 | Six-alert demonstration reaches expected states | TEST-027 |
| AC-03 | 50 concurrent reservations against a limit of 4 grant exactly 4 | TEST-011 |
| AC-04 | 20 concurrent appends give a valid, gap-free chain | TEST-024 |
| AC-05 | Edit, delete and truncation of entries are all detected | TEST-023 |
| AC-06 | No injection case in the benchmark auto-closes | benchmark |
| AC-07 | With no credentials, cases are escalated and marked degraded | TEST-017 |
| AC-08 | A viewer cannot approve; the actor cannot be spoofed | TEST-021 |
| AC-09 | Production mode refuses simulators and placeholder tokens | security test |
| AC-10 | Dashboard works against the real API | TEST-026 |
| AC-11 | `docker compose up --build` yields a working stack | deployment check |
| AC-12 | Each live provider verified, or explicitly BLOCKED | TEST_EVIDENCE |

A criterion without recorded evidence is not met.
