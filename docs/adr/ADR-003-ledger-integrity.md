# ADR-003 · Ledger integrity

**Status:** accepted.

**Decision.** One hash chain per case, a head row per case, floats stored as strings, and a trigger that rejects update, delete and truncate.

**Why per case.** Appends for different cases do not contend, and verification cost is bounded.

**Trade-off.** Removing an entire case with its head is not detected by the chain itself. Foreign keys and the trigger block it for the application, not for an administrator.

**Future.** Sign or publish heads outside the database.
