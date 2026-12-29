# SentinelLedger: architecture

The diagrams describe the source at commit `f1e8406`. Each section names the files it was drawn from.

## 1. System

```mermaid
flowchart LR
    src["Alert sources<br/>wazuh, sigma, generic"]
    user["Analyst's browser"]

    subgraph web["Dashboard server (Next.js)"]
        relay["Relay<br/>listed resources only,<br/>adds the token"]
    end

    subgraph api["API process (FastAPI)"]
        routes["/api/v1<br/>token and role checks"]
        ingest["Ingestion<br/>validate, normalise,<br/>deduplicate"]
        workers["Workers (asyncio tasks)<br/>LangGraph pipeline"]
        broker["Quota broker"]
    end

    pg[("PostgreSQL<br/>cases, queue, ledger,<br/>checkpoints, IOC cache,<br/>quota counters")]
    ti["Threat intelligence<br/>providers"]
    llm["Model service"]

    src -->|"bearer token"| routes
    user -->|"HttpOnly cookie"| relay --> routes
    routes --> ingest --> pg
    routes <--> pg
    workers <--> pg
    workers --> broker --> ti
    broker <--> pg
    workers -->|"redacted alert data"| llm
```

In the demonstration, both boxes on the right are replaced by in-process simulators. Files: [main.py](../backend/app/main.py), [routes.py](../backend/app/api/routes.py), [route.ts](../frontend/src/app/api/sentinel/%5B...path%5D/route.ts).

## 2. Agent orchestration

```mermaid
flowchart TD
    q["Case QUEUED"] --> claim["Worker claims it<br/>FOR UPDATE SKIP LOCKED,<br/>90 second lease, renewed while working"]
    claim --> t["1. triage (code)<br/>case bundle, telemetry gaps,<br/>injection detector,<br/>content assessment"]
    t --> e["2. enrichment (code)<br/>evidence through the quota broker"]
    e --> i["3. investigator (model)<br/>verdict, confidence,<br/>cited evidence ids"]
    i --> s["4. skeptic (model)<br/>concur or challenge,<br/>injection assessment"]
    s --> p["5. policy (code)<br/>13 checks"]
    p -->|"all pass"| c["CLOSED_BENIGN"]
    p -->|"any fails"| a["AWAITING_APPROVAL<br/>+ dry-run containment draft"]
    a --> h["Analyst or admin decides"]
    h --> x["CONTAINMENT_APPROVED"]
    h --> y["CLOSED_BENIGN<br/>(override)"]
    h --> z["ESCALATED"]
    z --> h
```

The graph is linear and fixed: no model chooses the next step. Each stage's output is written to the ledger under a stage key, so a resumed run returns the recorded output instead of calling again. A case that fails three times becomes `FAILED`. Files: [graph.py](../backend/app/agents/graph.py), [worker.py](../backend/app/services/worker.py), [model_stages.py](../backend/app/agents/model_stages.py), [approvals.py](../backend/app/cases/approvals.py).

### What a model stage can and cannot do

```mermaid
flowchart LR
    subgraph code["Code"]
        r["Redact secrets"]
        v["Validate the reply:<br/>strict schema, known<br/>evidence ids, one retry"]
    end
    subgraph model["Model"]
        m["Constant system prompt<br/>+ JSON data document<br/>No tools, credentials or database"]
    end
    r --> m --> v
    v -->|"invalid twice"| f["Fixed fallback:<br/>suspicious or challenge,<br/>valid = false"]
```

## 3. Quota broker

```mermaid
flowchart TD
    start["lookup(provider, type, value)"] --> cache{"Fresh cache<br/>entry?"}
    cache -->|yes| hit["Return cached record"]
    cache -->|no| conf{"Provider<br/>configured?"}
    conf -->|no| deg["Degraded record<br/>(or stale cache, marked degraded)"]
    conf -->|yes| res{"Reserve under a row lock:<br/>breaker closed, not blocked,<br/>within day and window limits?"}
    res -->|no| deg
    res -->|yes| fetch["Call with an 8 s timeout"]
    fetch -->|ok| store["Cache with a TTL, return"]
    fetch -->|"timeout or 5xx,<br/>attempts left"| res
    fetch -->|429| block["Block until Retry-After<br/>(60 s default), no retry"] --> deg
    fetch -->|"bad credentials"| open["Open breaker 15 minutes"] --> deg
    fetch -->|"other, or retries used up"| deg
```

Five consecutive final failures open the breaker for 60 seconds. A degraded record never counts as an answer from a required source. It has verdict `unknown`, unless it is a stale cache entry, which keeps its old verdict and is marked degraded. File: [quota_broker.py](../backend/app/broker/quota_broker.py).

Which sources are required, from [enrichment.py](../backend/app/agents/enrichment.py):

| Indicator | Required (every group needs one answer) | Optional |
|---|---|---|
| External IP | AbuseIPDB **and** VulnCheck C2 | VirusTotal, only if flagged or a required source failed |
| CVE | (VulnCheck KEV or CISA KEV) **and** (VulnCheck NVD or NVD) | |
| Hash, domain, URL | VirusTotal | |

Private and reserved addresses are never sent out.

## 4. Policy gate

```mermaid
flowchart LR
    subgraph inputs["Stored inputs"]
        a["Investigator"]
        b["Skeptic"]
        c["Content assessment"]
        d["Evidence"]
        e["Alert facts and history"]
    end
    gate{"evaluate()<br/>pure function,<br/>no I/O, no model"}
    a --> gate
    b --> gate
    c --> gate
    d --> gate
    e --> gate
    gate -->|"13 of 13"| close["Close"]
    gate -->|"12 or fewer"| person["Person decides"]
```

| Check | Passes only if |
|---|---|
| PG-01 | Investigator verdict is `benign` |
| PG-02 | Skeptic verdict is `concur` |
| PG-03 | Confidence is at least 0.85 (configurable) |
| PG-04 | Content assessment is `clean`: an operator approved this rule's shape and every raw field matches |
| PG-05 | No required evidence source is missing |
| PG-06 | No evidence is `malicious` or `suspicious` |
| PG-07 | No evidence is `unknown` |
| PG-08 | Severity is low or medium |
| PG-09 | Family is authentication, network, scheduled task, backup or other |
| PG-10 | Both model outputs passed validation |
| PG-11 | No required telemetry is missing |
| PG-12 | No person has escalated this case before |
| PG-13 | Skeptic's injection assessment is `clean` |

File: [policy_gate.py](../backend/app/agents/policy_gate.py). The content assessment is in [content.py](../backend/app/security/content.py).

## 5. Decision ledger

```mermaid
flowchart LR
    g["GENESIS<br/>64 zeros"] --> e1["1 alert.received"]
    e1 --> e2["2 triage"] --> e3["3 enrichment"] --> e4["4 investigation"] --> e5["5 skeptic"] --> e6["6 policy.decided"]
    e6 --> head["case_chain_heads<br/>sequence + head hash"]
    e6 -.->|"logged"| log["Application log<br/>(only outside copy)"]
```

```
entry_hash = SHA-256( previous_hash + ":" + canonical_json(entry fields) )
```

Protections, weakest assumption first:

| Protection | Stops | Does not stop |
|---|---|---|
| Triggers reject `UPDATE`, `DELETE`, `TRUNCATE` on the ledger | Application bugs and ordinary SQL | A superuser who disables triggers |
| Deferred trigger: `CLOSED_BENIGN` needs a recorded policy decision or analyst override | A code path that closes without a record | A forged ledger entry, or disabled triggers |
| Hash chain and head, checked by verify and replay | An edited, removed, duplicated or truncated entry | A rewrite of the whole chain **and** its head |

Files: [hash_chain.py](../backend/app/ledger/hash_chain.py), [service.py](../backend/app/ledger/service.py), [replay.py](../backend/app/cases/replay.py), [migrations](../backend/alembic/versions/).

## 6. Deployment

### Verified: processes on one Windows machine

```mermaid
flowchart LR
    b["Browser"] -->|"127.0.0.1:3000"| n["node: standalone server"]
    n -->|"127.0.0.1:8000"| p["python -m app.serve<br/>API + 2 workers"]
    p -->|"127.0.0.1:55432"| d[("PostgreSQL 17")]
```

### Run in CI: Docker Compose

```mermaid
flowchart LR
    proxy["TLS reverse proxy<br/>(not included)"] -.-> w["web<br/>127.0.0.1:3000"]
    w --> a["api<br/>127.0.0.1:8000"]
    a --> db[("db: postgres:17-alpine<br/>volume pgdata")]
    m["migrate<br/>(runs once)"] --> db
```

[docker-compose.yml](../docker-compose.yml) was built and run on Linux, in demo mode, by the [`verify` workflow](https://github.com/Unknown1502/SentinelLedger/actions/runs/52599211069). The API connects as the restricted role `sentinel_app`; only the one-off `migrate` service uses the database owner. It provides no TLS.

### Hosted demonstration

```mermaid
flowchart LR
    b["Browser"] -->|"https"| v["Vercel: Next.js dashboard"]
    v -->|"https + bearer token"| a["Render: API + workers<br/>one instance, demo mode"]
    a -->|"private network<br/>restricted role"| db[("Render: PostgreSQL")]
    o["Operator's machine<br/>provision_db.py"] -->|"owner, migrations only"| db
```

Running at https://sentinelledger.vercel.app. Steps: [DEPLOY](../deploy/DEPLOY.md); results: [acceptance record](../docs/DEPLOYED_ACCEPTANCE_REPORT.md).
