# 08 · Security Threat Model

## Assets
Closure decisions, ledger history, provider and model credentials, alert contents, quota budget.

## Trust boundaries
```mermaid
flowchart LR
  subgraph Untrusted
    AL[Alert content]
    PR[Provider responses]
    MO[Model output]
  end
  subgraph Trusted
    CODE[Validation + policy code]
    DB[(PostgreSQL)]
  end
  subgraph Privileged
    ADM[DB / host administrator]
  end
  AL --> CODE
  PR --> CODE
  MO --> CODE
  CODE --> DB
  ADM -.can rewrite.-> DB
```

## Threats
| ID | Threat | Control | Residual risk |
|---|---|---|---|
| T-01 | Prompt injection in an alert field closes the alert | Closure needs a `clean` content assessment against an operator-approved rule profile (PG-04), independent of any model; detector; reviewer must also answer `clean` (PG-13) | A value allowed by a loose `pattern` can carry text; a compromised source sending exactly approved values looks routine |
| T-02 | Model invents evidence | Evidence-ID validation; rationale is never used by policy | Rationale text can still be wrong |
| T-03 | Forged alerts flood the queue or burn quota | Token auth, per-token rate limit, size limit, cache, quota limits | A stolen ingest token can exhaust daily quota, which degrades to human review |
| T-04 | Attacker repeats alerts so a later real one is merged away | Merge only into open cases within 10 minutes with an identical fingerprint; merged alerts stay listed | Same-fingerprint variants in the window share one investigation |
| T-05 | SSRF via indicators | Fixed provider hosts, encoded path/query values, no redirects | |
| T-06 | Command injection into containment text | Indicators re-validated by type; strict username pattern | Analyst must still review before running anything |
| T-07 | Stored XSS in dashboard | React escaping, no raw HTML rendering, CSP | |
| T-08 | Token theft from the browser | httpOnly, SameSite=Strict cookie; server-side proxy; origin check on writes | Plain HTTP in local development |
| T-09 | Unauthorised approval | Role check server-side; actor taken from the token, never from the request | Shared tokens weaken attribution |
| T-10 | Ledger edited | Hash chain, head row, append-only trigger | **A database administrator can rewrite the chain and head.** External anchoring of head hashes is the mitigation; not implemented |
| T-11 | Secrets leak to model or logs | Redaction, no raw payloads in logs | Pattern-based redaction misses unusual formats |
| T-12 | Poisoned provider data | Evidence only tightens or informs; `clean` alone never closes | Provider false negatives |
| T-13 | Poisoned analyst feedback steers the investigator | Only authenticated analysts write it; policy unaffected | |
| T-14 | Simulator used in production | Startup refuses (SEC-010) | |
| T-15 | Data sent to third parties | Only external indicators go to providers; alert text goes to the configured model | Operators must choose a model endpoint they trust |
| T-16 | Crafted alert strings make a parser run for seconds and stall the service | Linear-time redaction rules, timing tests, payload limits | Parsing still runs on the event loop, up to the payload limit |
| T-17 | Credentials inside a URL reach the ledger, a viewer or a provider | Userinfo removed and secret query values masked before extraction | Secrets in a URL path or an unusual parameter name are not recognised |
| T-18 | Huge request body exhausts the dashboard server | Bodies read with a hard cap (4 KB sign-in, 16 KB relay) | A reverse proxy should also limit size and connection rate |
| T-19 | Characters PostgreSQL cannot store turn a decision into a server error | Same cleaning as alert input | |
