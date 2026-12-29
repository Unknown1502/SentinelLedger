# Provenance

## How the code was written

- Written for the Zyrelyx Global AI Hackathon, December 2026, with AI assistance (Claude Code). The same assistant wrote the tests and ran the security review, so **none of it is independent review**.
- No starter template and no copied third-party source code. Dependencies and their licences: [THIRD_PARTY_NOTICES](THIRD_PARTY_NOTICES.md).
- Version control started on 27 December 2026, after the first build. Work done before that is not in the commit history; the first commit is the state at that moment.

## How the published history was made

The working repository's history was not rewritten. The published one is a copy in which each commit was recreated with:

- the same file tree, parent order, author date and commit date;
- the same author and committer name and email address as in the working repository. The owner authorised publishing that personal address on 29 December 2026;
- the tool co-author line removed from the commit message, at the owner's request. The assistance is disclosed above.

Commit identifiers therefore differ. Documents and reports quote the **original** identifiers.

The publication copy then adds one commit that fills in the table below. It has no original counterpart.

<!-- mapping:start -->
| Original commit | Published commit |
|---|---|
| `6fe5c0f` | `86a2226` |
| `b2b0c88` | `771a307` |
| `2ee3231` | `3b610ed` |
| `c61a3e0` | `dca773c` |
| `f1e8406` | `d56047a` |
| `ea54e13` | `30b6e1c` |
| `03b11d3` | `1024d9d` |
| `ad091bd` | `3300680` |
| `7ddee48` | `c10dd19` |
| `681b651` | `324b280` |
| `615317f` | `9c64f2c` |
| `89f3c36` | `a6c968d` |
| `7a3cd0f` | `558a29c` |
| `1b7d5c6` | `10932ba` |
| `981425d` | `50262da` |
| `56079e3` | `27b0726` |
<!-- mapping:end -->

## Which revision was tested

| Original commit | What it is |
|---|---|
| `6fe5c0f` | Baseline, including the false closure of BM-24 |
| `b2b0c88` | Adds the adversarial check that measured it |
| `2ee3231` | The closure fix (ADR-006); the release code tested on 27 December |
| `c61a3e0` | Evidence documents and reports only |
| `f1e8406` | Fixes from the end-to-end audit and release checks; adds `deploy/` and the CI workflow. **The tested release code** |

Commits after `f1e8406` change documents, evidence and submission materials (including the demonstration's alert-sending script), not the application, its tests or its deployment scripts. Results for each revision are in [TEST_EVIDENCE](docs/TEST_EVIDENCE.md).

## Data

All alerts in `eval/` are synthetic and written for this project.
