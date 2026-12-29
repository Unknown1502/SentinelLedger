# SentinelLedger: questions judges may ask

Paths are relative to this folder. Benchmark and local-model figures are from commit `2ee3231`; the application code is `615317f`, with 310 backend and 6 browser tests passing and the forced-benign results unchanged ([TEST_EVIDENCE](../docs/TEST_EVIDENCE.md), E17, E19, E20).

## Architecture

### 1. Why more than one agent?

The two model stages have opposite jobs and separate output contracts: the investigator reaches a verdict and cites evidence; the skeptic tries to disprove it and judges whether the alert is trying to manipulate the reader. The gate needs both to agree. To be precise about the word: there are five stages, and only two call a model. We have **not** run an ablation showing that two stages beat one.

### 2. Is the skeptic really independent?

Only partly. It is a separate call with its own prompt and can be given a different model. By default it is the same model, and it sees the investigator's verdict and the detector's flag, so it can be anchored by them. In the simulated demo it is a rule that copies the detector. Independence is not what the safety result rests on.

### 3. How does the skeptic work?

It receives the redacted alert, the evidence records, the automated checks and the investigator's answer. It returns `concur` or `challenge`, blind spots, a risk score, and an injection assessment of `clean`, `suspected` or `unknown`. `challenge` fails PG-02, and anything but `clean` fails PG-13. If it gives no valid answer twice, the recorded result is `challenge` and `unknown`. See [model_stages.py](../backend/app/agents/model_stages.py).

### 4. Why LangGraph?

For a fixed pipeline with PostgreSQL checkpoints, so an interrupted case resumes at the stage it reached. It is deliberately linear: no model picks the next step or a tool. A plain function chain would also work for five steps; LangGraph gives the checkpointing and a clear node structure. We do not use its `interrupt()` for approvals: approval is a database state machine, so authorisation does not depend on library internals. See [ADR-002](../docs/adr/ADR-002-agent-orchestration.md).

### 5. How are the agents isolated?

Isolation is by interface, not by process: both run in the API process. A model only ever receives a constant system prompt and a JSON document, and only returns JSON that code validates. It is given no tools, credentials or database session. It cannot call a provider; enrichment has already happened. Titles of related cases are not passed to it, because another alert's author wrote them.

### 6. Why PostgreSQL for queue, cache, quota and ledger?

One transactional store. A case's status, its ledger entry and its chain head commit together. Row locks give the queue (`SKIP LOCKED`) and atomic quota reservation. It avoids running a separate broker or cache at this scale. Throughput at high volume has not been load tested.

## Safety and prompt injection

### 7. Can a language model close an alert on its own?

No. A model returns data. Only the gate sets `CLOSED_BENIGN`, and it also needs the operator-approved content shape, evidence and alert facts, which no model controls. The other path to closure is a signed-in analyst's override.

### 8. How is prompt injection handled?

In layers, and detection is the weakest one. (1) Alert text travels as data, never in the system prompt. (2) Models have no tools. (3) A pattern detector, with Unicode folding and base64 decoding, can only make the assessment worse. (4) The content check requires every raw field to match an approved shape. (5) The skeptic must also say `clean`. A model can still be fooled; the design assumes it will be.

### 9. What happens if the model is completely fooled?

We replaced both models with one that always answers "benign, clean, concur". 0 of 5 benchmark injection samples closed and 0 of 30 placements of new sentences closed, while 3 of 3 routine controls did close. Reproduce with [run_adversarial.py](../eval/run_adversarial.py).

### 10. Did you ever get this wrong?

Yes. The first version closed BM-24, a comment saying the SOC lead had already reviewed it, and closed 30 of 30 further sentences in the same test. The gate asked whether anything was detected. It now asks for proof of routine content. See [ADR-006](../docs/adr/ADR-006-verified-clean-before-closure.md).

### 11. Then how could an attacker still get an alert closed?

By sending exactly the approved values from a compromised source, so it is indistinguishable from the routine job; through an approval written with a loose pattern; by altering the profile file; or by holding an analyst's or administrator's credentials.

### 12. Who writes the approved profiles, and does that scale?

An operator, per rule. The file is loaded at startup and a bad file stops startup. It is a trust root and should be reviewed like code. It is more work, and it is opt-in by design. We have no data on how much real traffic could be approved. There is no editor or suggestion tool for profiles.

### 13. Does an alert with no indicators pass the evidence checks?

Yes, because there is nothing to look up. For such alerts the content check is the main control. That is why it demands an exact approved shape.

## Evidence and providers

### 14. How are evidence ids validated?

An id is derived from the provider, the indicator and the digest of the response. The investigator may only cite ids that are in the pack it was given; anything else rejects the whole reply. `confirmed_threat` without a citation is rejected. A `benign` answer may cite nothing. See `test_fabricated_evidence_id_is_rejected`.

### 15. How does quota management work?

Cache first. Then, under a database row lock, the broker checks the circuit breaker, any `Retry-After` block, the daily limit and rolling windows, and records the reservation before calling. Concurrent workers cannot exceed a limit (`test_concurrent_reservations_never_exceed_the_limit`). Simulated traffic is counted under separate keys so it never consumes real quota.

### 16. What happens on HTTP 429?

The call is not retried. The provider is blocked until `Retry-After` (60 seconds if absent, capped at a day). Lookups in that time get a degraded record, or stale cache marked degraded. If that leaves a required source unanswered, PG-05 fails; an `unknown` verdict fails PG-07. The case goes to a person.

### 17. Why are providers simulated?

We have no credentials for AbuseIPDB, VulnCheck, VirusTotal or the Claude API. NVD and CISA KEV need none and were verified live. Simulated records are labelled, kept in a separate cache namespace, and refused in production mode. We did not fabricate responses and present them as real.

### 18. How confident are you in the untested adapters?

Moderately at most. They are tested against responses built from the providers' documentation. An unrecognised format is treated as degraded, not clean, so the likely failure is more cases for people, not false closures. That expectation is not a live test.

## Ledger and replay

### 19. How does the hash chain work?

One chain per case. `entry_hash = SHA-256(previous_hash + ":" + canonical_json(entry))`, starting from 64 zeros. A head row stores the last sequence number and hash. Verification recomputes from the start and compares with the head, so editing, removing, reordering or truncating entries is reported with the first bad position.

### 20. Can an administrator rewrite the whole database?

Yes. Someone with that access can disable the triggers, rewrite every entry and the head, and verification will pass. The only outside copy of head hashes is the application log. Publishing or signing heads externally is the fix, and it is not built. So the ledger is **tamper-evident against partial edits**, not tamper-proof. A second limit: whoever holds the application's own database password cannot change or remove entries, but can append new ones that verify.

### 21. What does replay actually do?

It verifies the chain, returns the recorded timeline, and re-runs the policy function on the recorded inputs to compare the decision. It calls no model or provider. It refuses a broken chain with HTTP 409. A decision made under an older policy version is shown but not re-judged. Replaying history with a different model is not implemented.

## Operations and results

### 22. How good is it? What is the accuracy?

We make no accuracy claim. The benchmark is 31 hand-written alerts. With simulated models it tests pipeline behaviour: no false closure, 20% false escalation, no injection case closed. With a local 7B model: no injection case closed, but 90% of routine alerts escalated.

### 23. Why is the local model so slow?

A 7-billion-parameter model running on a four-core laptop CPU with no GPU, two calls per alert, with about 0.24 GB of free memory at worst. Median 134.8 s, p95 651.1 s. A GPU or hosted model would change latency; we have not measured either.

### 24. Is it cheaper than analyst time?

Not shown. With the local model it saved almost no analyst work. Cost is recorded per case only when token prices are configured, and no paid model has been run.

### 25. How is access controlled?

Bearer tokens with four roles: ingest, viewer, analyst, admin. Constant-time comparison, at least 32 characters, rate limited. The dashboard keeps the token in an HttpOnly, SameSite=Strict cookie and relays only listed resources, checking the request's origin. There is no per-user sign-in or MFA.

### 26. What happens if a worker dies mid-investigation?

Its lease expires, another worker claims the case and resumes from the checkpoint. Stages already in the ledger are not run again. After three attempts the case is marked `FAILED` for a person.

### 27. Does it execute containment?

No. It drafts actions and records approval. No code acts on a firewall, host or account.

### 28. What are the deployment limitations?

A demonstration runs on Render and Vercel free plans; its API sleeps when idle, and the Compose stack has run only in GitHub CI. One API instance only, with the workers inside it. The compose file has no TLS; it runs the service as a restricted database role created by `deploy/provision_db.py`. See [LIMITATIONS_AND_DISCLOSURES](LIMITATIONS_AND_DISCLOSURES.md).

### 29. What remains before production?

1. Run the containers outside CI, with a real model and live sources.
2. An independent security review.
3. Live tests of every provider and the hosted model.
4. TLS and a secret manager, and the restricted database role on every deployment.
5. External anchoring of chain heads.
6. Per-user identity, and a second approver for overrides.
7. A benchmark on real, labelled traffic with approvals written by someone else.

### 30. Did AI write this?

It was built with an AI coding assistant, and the repository says so. Ask us about any part of it: the decisions are recorded in [docs/adr](../docs/adr/), and the evidence names commands and exit codes.
