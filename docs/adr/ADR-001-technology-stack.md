# ADR-001 · Technology stack

**Status:** accepted.

**Decision.** Python 3.12, FastAPI, Pydantic 2, SQLAlchemy 2.1 async (asyncpg), Alembic, httpx, LangGraph with the PostgreSQL saver, PostgreSQL 16+; Next.js 16, React 19, TypeScript 5.9, Tailwind 4, TanStack Table 8. Versions are pinned in `backend/requirements.lock` and `frontend/package-lock.json`.

**Model abstraction.** A small in-house interface over the official `anthropic` SDK (Messages API, structured output, server-side refusal fallbacks, no tools) and a plain HTTP client for OpenAI-compatible chat completions, instead of LiteLLM. Reason: we need one JSON completion call, and a large dependency that holds every provider credential adds supply-chain risk.

**Not used.** Redis (PostgreSQL row locks suffice), pgvector (no demonstrated similarity need; feedback is matched by rule and family), TypeScript 7 (too new for the toolchain).

**Consequence.** Two PostgreSQL drivers are installed, because the LangGraph saver requires psycopg.
