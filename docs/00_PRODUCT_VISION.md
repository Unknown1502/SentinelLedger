# 00 · Product Vision

## Problem
Lean security teams receive more alerts than they can investigate. LLM-assisted triage can help, but it adds a new risk: alert fields (user agents, command lines, filenames) are written by attackers, and a model that reads them can be talked into closing the alert about its own attacker.

## Vision
SentinelLedger is a self-hostable SOC triage service whose central promise is: **a model's opinion alone can never close an alert.** Closure needs deterministic policy checks to pass on evidence the model cannot write, and every step is recorded in a hash-chained ledger.

## Users
| Persona | Need |
|---|---|
| Tier-1 analyst (1-5 person team) | A prioritised queue with evidence already gathered and a clear reason why each case needs them |
| Security lead | Proof of who decided what, and why |
| Integrator / MSSP engineer | A webhook that accepts Wazuh, Sigma-style or plain JSON alerts |

## Goals
1. Every accepted alert reaches a terminal or waiting state; none is silently dropped.
2. Free-tier threat-intel limits are never exceeded, including under concurrency.
3. Missing evidence is visible and blocks auto-closure.
4. Any change to a recorded decision is detectable.

## Non-goals
- Executing containment. Output is a dry-run recommendation only.
- Replacing a SIEM, SOAR or case-management product.
- Multi-tenancy, SSO, or high availability in this release.
- Claiming detection accuracy. The bundled dataset tests pipeline behaviour, not real-world accuracy.

## Anti-goals (failure even if it "works")
- A demo that shows fabricated evidence as real.
- Hiding that a provider or model was unavailable.
- A policy decision that a prompt can change.

## Prior art and honest positioning
Open-source tools already do LLM triage of Wazuh alerts with human review and audit logs (for example SocTalk). SentinelLedger does not claim to be first. Its emphasis is injection-resistant closure, quota-safe enrichment and independently verifiable history.
