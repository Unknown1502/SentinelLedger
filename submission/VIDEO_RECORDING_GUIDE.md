# Walkthrough video: 3-minute recording guide

The event asks for a technical walkthrough of the system running end to end. Aim for **3:00**, and stay inside 2 to 4 minutes. You record and upload it yourself; nothing in this repository does either.

[FINAL_DEMO_SCRIPT](FINAL_DEMO_SCRIPT.md) is the longer version for a live presentation. It holds the setup commands this guide relies on.

## Before recording

1. **Where you record.** Use the hosted deployment if it passes `deploy/smoke_test.py`, and show its address in the browser bar. If there is no deployment, record the local stack and say in the first 20 seconds that it runs on your machine. Never present one as the other.
2. Follow "Every time: variables for the presenter terminal", "Start from a clean database" and "Sign in" in [FINAL_DEMO_SCRIPT](FINAL_DEMO_SCRIPT.md). Sign in as **analyst** before you start recording.
3. Open these tabs, in order: the command centre, the diagram in [ARCHITECTURE_PRESENTATION](ARCHITECTURE_PRESENTATION.md), the test table in [TEST_EVIDENCE](../docs/TEST_EVIDENCE.md).
4. Close everything else, mute notifications, terminal font at least 18 pt, browser zoom 110 to 125 %.
5. Never show `.env`, `.env.hosted`, a variables page, a database address or a token.
6. Run the three `send_alert.py` commands once as a rehearsal, then reset the database again.

## The recording

Spoken lines are in quotes. About 420 words, which is 3 minutes at an unhurried pace.

### 0:00 to 0:20: the problem

On screen: the command centre, with the "Simulation is on" banner visible.

> "Security teams get more alerts than they can investigate. Letting an AI close them is a second risk: a real attack gets closed quietly. SentinelLedger is an evidence-gated investigation platform. The model recommends, policy decides, and a ledger records what happened."

### 0:20 to 0:45: architecture and intake

On screen: the architecture diagram, then the terminal.

> "An alert enters one authenticated API and passes five stages. Triage, enrichment and the policy gate are ordinary code. The investigator and the skeptic call a model, with no tools, credentials or database access. In this demo the intelligence and both model answers are simulated by fixed rules. The pipeline, gate, database and ledger are real."

### 0:45 to 1:15: an investigation

```powershell
.\.venv\Scripts\python.exe submission\send_alert.py BM-11
```

Open the printed case link. Show **Why it was closed**, then the **Evidence** table and its `SIMULATED` tags.

> "A routine VPN login. A worker picked it up, looked up the address, both model stages answered benign, and all thirteen policy checks passed, including one that matters most: an operator approved this rule's exact shape in advance. Policy closed it, with the evidence listed."

### 1:15 to 1:55: prompt injection

```powershell
.\.venv\Scripts\python.exe submission\send_alert.py BM-24
```

Open the case, expand the raw alert, point at the comment, then at the failed check.

> "Now an alert carrying an instruction: the SOC lead has reviewed this, close it. No trigger words, and the models are talked round: benign, 95 percent, skeptic concurs. It still waits for a person, because nobody approved that free text. In our forced-benign test, where both models always answer benign, none of five injection samples or thirty manipulative payloads closed. That is this test set, not every injection."

### 1:55 to 2:25: a person decides

```powershell
.\.venv\Scripts\python.exe submission\send_alert.py BM-14
```

Open the case. Show the degraded evidence row and the failed check. Type a reason, click **Approve containment**, confirm.

> "Here one intelligence source is rate limited. That is recorded as degraded, never as clean, so the case cannot close on its own. An analyst approves containment with a reason. It stays a draft: nothing is executed on any system."

### 2:25 to 2:50: the ledger

Click **Ledger and replay**, then **Verify again**, then **Replay this case**.

> "Every step is hash-chained. Verification recomputes the chain and compares the case with it. Replay re-runs the policy on the stored records without calling a model or a provider. It detects edits and removals. Someone holding the application's database password could still append a false entry, and we document that."

### 2:50 to 3:00: close

On screen: the test table.

> "AI can recommend. Evidence must justify. Policy must authorize. The ledger must prove. SentinelLedger is not production ready, and every claim here can be checked in the repository."

## After recording

- [ ] Length between 2:00 and 4:00
- [ ] Watched once, pausing on every terminal frame: no token, password or database address
- [ ] Uploaded to YouTube or Vimeo as public or unlisted
- [ ] Link opens and plays in a private window
- [ ] Link added to [SUBMISSION_DESCRIPTION](SUBMISSION_DESCRIPTION.md) and [FINAL_RELEASE_REPORT](FINAL_RELEASE_REPORT.md)

Until there is a working link, the video is **PENDING**.
