# ADR-005 · Security boundaries

**Status:** accepted.

**Decision.** Treat alerts, provider responses and model output as untrusted. Models get no tools. Closure is decided by a pure function. Static bearer tokens with roles; the dashboard proxies through its own server and keeps the token in an httpOnly cookie.

**Why static tokens.** Smallest mechanism that gives authenticated roles in this scope. Per-user identity (OIDC) is the production path.

**Consequence.** Attribution is only as good as token handling: give each person their own named token.
