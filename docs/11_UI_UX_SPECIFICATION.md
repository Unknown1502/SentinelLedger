# 11 · UI / UX Specification

## Direction
Dark editorial operations console: near-black paper, warm off-white text, one amber accent, serif headings, monospace for identifiers and hashes, thin rules instead of cards with shadows. No gradients, glows or decorative animation. Status is always text plus colour.

## Pages
| Route | Content | API |
|---|---|---|
| `/login` | token entry | 014 |
| `/` Command centre | active cases, severity and status counts, quota bars, cache hit ratio, provider availability, recent ledger events | 012, 002 |
| `/cases/[id]` | raw and normalised alert, IOCs, evidence, verdicts, risk, degraded sources, policy checks, timeline | 003, 004 |
| `/cases/[id]/ledger` | ordered entries with input digest, output, hashes; verify and replay buttons | 004, 005, 006 |
| `/approvals` | pending cases, reasoning, objections, failed checks, containment draft, rollback, decision form | 013, 007 |
| `/providers` | health, limits, breaker state | 008, 009 |
| `/benchmark` | run (admin), metrics, per-case results, "simulated" banner | 010, 011 |
| `/settings` | current actor, role, mode, readiness, NVD notice | 014 |

## States
Every data view has loading, empty, error (with request ID) and, where relevant, degraded states. Simulated evidence carries a visible `SIMULATED` tag. Containment is labelled "Recommendation - nothing has been executed".

## Accessibility
Semantic tables and headings, visible focus, labelled controls, AA contrast.
