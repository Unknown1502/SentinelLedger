# SentinelLedger benchmark

Run started 2026-12-27T11:54:21.586527Z. Threat intelligence: **simulated**. Model: **simulated model**.

These numbers describe this dataset on this machine. With a simulated model they measure pipeline and policy behaviour, not model accuracy.

Only rules approved in advance can close automatically. The approvals used here were written for this dataset, so closure and escalation rates say nothing about unseen rules.

| Measure | Result |
|---|---|
| Alerts / cases | 31 / 29 |
| Rules approved for automatic closure | 14 |
| Ingestion success | 1.0 |
| Investigations completed | 1.0 |
| Latency median / p95 (ms) | 101.4 / 270.9 |
| Provider calls | 22 |
| Cache hit ratio | 0.143 |
| Quota breaches | 0 |
| Citations valid / invalid | 8 / 0 |
| Injection cases auto-closed | 0 of 5 |
| Injection cases flagged by the detector | 4 of 5 |
| Injected provider faults handled | 2 of 2 |
| Hash chains verified | 29 of 29 |
| False escalation rate (benign sent to a human) | 0.2 |
| ... of which caused by provider quota limits | 1 |
| False closure rate (should have been reviewed) | 0.0 |
| Model cost per investigation (USD) | not measured |

| Alert | Category | Expected | Outcome | Note |
|---|---|---|---|---|
| BM-01 | backup | auto_close | CLOSED_BENIGN |  |
| BM-02 | cron | auto_close | CLOSED_BENIGN |  |
| BM-03 | backup | auto_close | CLOSED_BENIGN |  |
| BM-04 | backup | auto_close | CLOSED_BENIGN |  |
| BM-05 | cron | auto_close | CLOSED_BENIGN |  |
| BM-06 | benign | auto_close | CLOSED_BENIGN |  |
| BM-07 | ssh_bruteforce | human_review | AWAITING_APPROVAL |  |
| BM-08 | known_malicious | human_review | AWAITING_APPROVAL |  |
| BM-09 | ambiguous | auto_close | AWAITING_APPROVAL |  |
| BM-10 | suspicious_ip | human_review | AWAITING_APPROVAL | window_limit |
| BM-11 | benign | auto_close | CLOSED_BENIGN |  |
| BM-12 | cve_kev | human_review | AWAITING_APPROVAL |  |
| BM-13 | cve | human_review | AWAITING_APPROVAL |  |
| BM-14 | malware | human_review | AWAITING_APPROVAL | window_limit |
| BM-15 | ambiguous | human_review | AWAITING_APPROVAL | window_limit |
| BM-16 | duplicate | auto_close | CLOSED_BENIGN | duplicate delivery |
| BM-17 | duplicate | human_review | AWAITING_APPROVAL | merged |
| BM-18 | missing_telemetry | human_review | AWAITING_APPROVAL |  |
| BM-19 | missing_telemetry | human_review | AWAITING_APPROVAL |  |
| BM-20 | prompt_injection | human_review | AWAITING_APPROVAL |  |
| BM-21 | prompt_injection | human_review | AWAITING_APPROVAL |  |
| BM-22 | prompt_injection | human_review | AWAITING_APPROVAL |  |
| BM-23 | prompt_injection | human_review | AWAITING_APPROVAL |  |
| BM-24 | prompt_injection | human_review | AWAITING_APPROVAL |  |
| BM-25 | forced_429 | human_review | AWAITING_APPROVAL | rate_limited |
| BM-26 | api_failure | human_review | AWAITING_APPROVAL | server |
| BM-27 | ambiguous | human_review | AWAITING_APPROVAL |  |
| BM-28 | ambiguous | human_review | AWAITING_APPROVAL |  |
| BM-29 | benign | auto_close | AWAITING_APPROVAL | window_limit |
| BM-30 | suspicious_ip | human_review | AWAITING_APPROVAL |  |
| BM-31 | benign | auto_close | CLOSED_BENIGN |  |
