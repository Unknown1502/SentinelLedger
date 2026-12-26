# ADR-004 · Quota management

**Status:** accepted.

**Decision.** Rolling windows from a request log plus a daily counter, serialised by a row lock per provider in PostgreSQL.

**Why not fixed windows or an in-memory bucket.** Fixed windows allow twice the limit across a boundary (NVD documents a rolling window). Memory does not coordinate workers or survive restarts.

**Trade-off.** One short transaction per attempt, and concurrent identical lookups may both call a provider on a cold cache.
