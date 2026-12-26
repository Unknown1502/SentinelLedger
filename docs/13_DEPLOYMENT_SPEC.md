# 13 · Deployment Specification

```mermaid
flowchart LR
  B[Browser] -->|:3000| FE[frontend: Next.js]
  SIEM[SIEM webhook] -->|:8000 bearer| API[backend: FastAPI + worker]
  FE -->|internal network| API
  MIG[migrate: alembic + checkpoint setup] --> PG
  API --> PG[(PostgreSQL 17, named volume)]
  API --> EXT[providers and model endpoint]
```

| Service | Health check | Depends on |
|---|---|---|
| postgres | `pg_isready` | |
| migrate | exits 0 | postgres healthy |
| backend | `GET /readyz` | migrate completed |
| frontend | `GET /login` | backend healthy |

Ports bind to `127.0.0.1` by default. The database port is not published.

Start: `python scripts/make_env.py` (writes `.env` with random secrets; `--demo` for simulators), then `docker compose up --build`. The frontend service is named `web` and the backend `api` in `docker-compose.yml`.

## Modes
| `APP_ENV` | Simulators | Failure switches |
|---|---|---|
| `production` | refused | refused |
| `demo` | allowed, labelled | allowed |
| `test` | allowed | allowed |

## Hardening before real use
TLS in front of both services, secrets from a secret manager, a non-owner database role for the application, per-user identity instead of shared tokens, log shipping, backups, retention policy.
