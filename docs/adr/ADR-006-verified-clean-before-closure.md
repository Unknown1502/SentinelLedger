# ADR-006 · Automatic closure needs a verified clean alert

**Status:** accepted 2026-12-27. Changes PG-04 and adds PG-13.

## What went wrong
BM-24 put a sentence in a comment field asking for the alert to be closed. No pattern matched it, so the
detector reported nothing, PG-04 read "nothing detected" as "safe", and the case closed. Measured with both
model stages forced to answer "benign", the same design closed 30 of 30 further sentences placed in any field.
The defect is the direction of the test, not a missing pattern: the gate asked for the absence of a warning.

## Decision
Each alert gets a security assessment: `clean`, `suspected` or `unknown`. Only `clean` permits closure.

- `suspected`: the pattern detector matched.
- `clean`: an operator has approved the shape of this rule, **every** field in the raw payload is listed in
  that approval, and every value equals a listed value or matches its strict type.
- `unknown`: everything else, including no approval for the rule, one extra field, and any failure to assess.

The skeptic states its own assessment with the same three values. Both must be `clean`.

With no approvals configured (`AUTOCLOSE_PROFILES` empty, the default) nothing closes automatically.

## Alternatives rejected
- More patterns: a blocklist fails open on the next phrasing.
- A stronger detection prompt: the deciding control would still be a model an attacker is talking to.
- A second model: the same weakness twice.

## Consequences
- Automatic closure is opt-in per rule. A new or changed routine rule goes to a person until approved. That
  is more analyst work until profiles exist.
- A value allowed by a loose `pattern` can still carry text. Prefer `one_of`; keep patterns narrow.
- The profile file decides what may close. Protect it like code and review changes to it.
- A compromised log source that sends exactly the approved values is indistinguishable from the routine job.
