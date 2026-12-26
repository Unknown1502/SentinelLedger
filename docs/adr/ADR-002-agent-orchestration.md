# ADR-002 · Agent orchestration

**Status:** accepted.

**Decision.** A linear five-node LangGraph with PostgreSQL checkpoints. Only Investigator and Skeptic call models. Human approval is a database state machine after the graph ends, not `interrupt()`.

**Why.** IOC extraction, enrichment and policy must be reproducible. A paused graph would tie authorisation to library internals and make concurrent decisions harder to control.

**Rejected.** A free-form agent that chooses its own tools: it could spend quota and be steered by alert text.

**Consequence.** No dynamic re-planning; adding a stage means editing the graph.
