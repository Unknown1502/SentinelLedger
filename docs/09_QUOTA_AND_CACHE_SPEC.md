# 09 · Quota and Cache Specification

## Provider capability matrix
Checked against official documentation on 27 December 2026.

| Provider | Endpoint used | Auth | Documented limit | Restrictions | Live verified |
|---|---|---|---|---|---|
| AbuseIPDB v2 | `GET api.abuseipdb.com/api/v2/check` | header `Key` | 1,000 checks/day free; `429` + `Retry-After`; resets 00:00 UTC | | see TEST_EVIDENCE |
| VulnCheck KEV | `GET api.vulncheck.com/v3/index/vulncheck-kev?cve=` | `Authorization: Bearer` | 1,000 req/min community; `Retry-After: 60` | free account | see TEST_EVIDENCE |
| VulnCheck C2 | `GET .../v3/index/vulncheck-c2?ip=` | same | same | community index, 30-day window for scanner records | see TEST_EVIDENCE |
| VulnCheck NVD2 | `GET .../v3/index/nist-nvd2?cve=` | same | same | | see TEST_EVIDENCE |
| NVD 2.0 | `GET services.nvd.nist.gov/rest/json/cves/2.0?cveId=` | header `apiKey` optional | 5 / 30 s without key, 50 / 30 s with | must show NVD notice | see TEST_EVIDENCE |
| CISA KEV | `GET www.cisa.gov/.../known_exploited_vulnerabilities.json` | none | none published; feed cached 1 h | | see TEST_EVIDENCE |
| VirusTotal v3 | `GET www.virustotal.com/api/v3/{ip_addresses,files,domains,urls}/...` | header `x-apikey` | 4/min, 500/day | **Public API must not be used in commercial products or in business workflows that do not contribute new files** | see TEST_EVIDENCE |

VirusTotal is therefore **disabled unless** `VIRUSTOTAL_API_KEY` is set **and** `VIRUSTOTAL_TERMS_ACKNOWLEDGED=true` (non-commercial research, or a premium licence).

NVD notice shown in the dashboard: "This product uses data from the NVD API but is not endorsed or certified by the NVD."

## Request lifecycle
```mermaid
flowchart TD
  L[lookup provider, indicator] --> C{fresh cache?}
  C -->|yes| HIT[return cached evidence]
  C -->|no| CONF{configured?}
  CONF -->|no| DEG[degraded record]
  CONF -->|yes| R[reserve: lock provider row]
  R --> K{breaker open, blocked_until, window or day full?}
  K -->|yes| STALE{stale cache?}
  STALE -->|yes| S[stale evidence, degraded]
  STALE -->|no| DEG
  K -->|no| CALL[HTTP call, 8 s timeout]
  CALL -->|2xx / valid 404| P[parse, cache, reset breaker]
  CALL -->|429| B[set blocked_until from Retry-After] --> STALE
  CALL -->|401/403| M[open breaker 15 min] --> STALE
  CALL -->|timeout / 5xx| T{attempts left?}
  T -->|yes, backoff + jitter| R
  T -->|no| F[count failure; open breaker after 5] --> STALE
```

## Rules
- Every HTTP attempt, including retries, reserves quota first.
- Windows are **rolling**, counted from request-log rows using the database clock. Daily counters reset at 00:00 UTC.
- A broker call never waits for a window to reopen; it degrades. Retry backoff is capped at 4 s.
- Limits are configurable defaults, not guaranteed entitlements.
- Errors and degraded results are never cached.

## TTL
| Evidence | TTL |
|---|---|
| `clean` / `not_listed` IP, hash, domain | 24 h |
| `malicious`, `suspicious`, `unknown` | 1 h |
| CVE metadata | 7 days |
| KEV membership | 1 h |

Cache rows store provider, fetch time, expiry, response digest and the parsed observation, in a `live` or `sim` namespace.

## Failure switch
`SIMULATE_VT_429=true` makes the simulated VirusTotal return 429. Honoured only when `APP_ENV` is `demo` or `test` (SEC-010).
