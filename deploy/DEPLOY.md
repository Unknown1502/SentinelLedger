# Deploying the public demonstration

A demo-mode deployment with **simulated intelligence and model verdicts** and synthetic alerts only. It is not a production setup.

**Status: deployed on 30 December 2026 on Render (API and PostgreSQL) and Vercel (dashboard), both free plans.** Results: [DEPLOYED_ACCEPTANCE_REPORT](../docs/DEPLOYED_ACCEPTANCE_REPORT.md). The sections from "Cost" onwards describe the Railway alternative, which has **not** been run; steps 2 and 5 there apply to both.

## What the demonstration runs on: Render and Vercel

1. Generate the secrets: `python scripts/make_env.py --demo --out <a file outside any synced folder>`.
2. Database: `render pg create --name sentinelledger-db --database-name sentinelledger --database-user sentinel_owner --plan free --version 17 --region virginia`. It starts with no outside access.
3. Allow only your address (`render pg update <id> --ip-allow-list "cidr=<address>/32,description=setup"`), run step 2 below with the external connection string as `OWNER_DATABASE_URL`, then close it (`render pg update <id> --clear-ip-allow-list`).
4. API: `render services create --type web_service --repo <this repository> --branch main --runtime docker --plan free --region virginia --health-check-path /readyz --auto-deploy=false`, with the variables of step 3 below except `RAILWAY_DOCKERFILE_PATH`, and `DATABASE_URL` built from the **internal** host. In Git Bash set `MSYS_NO_PATHCONV=1`, or `/readyz` is rewritten into a Windows path.
5. In the Render dashboard set **Dockerfile Path** to `./backend/Dockerfile` and leave **Docker Build Context Directory** at `.`; the command-line tool cannot set it. Deploy.
6. Dashboard: from `frontend/` of a clean checkout, `vercel link`, `vercel env add API_URL production` with the Render address, `vercel deploy --prod`.
7. Run step 5 below against the two addresses.

A free Render service sleeps after 15 idle minutes, and the free database expires 30 days after it is created ([Render free](https://render.com/docs/free)). To reset the demonstration, repeat step 3 with `--wipe-all-data`, restart the service and run step 5.

```
browser ──https──> Vercel: dashboard (frontend/)  ──https + bearer──> Railway: API + workers ──private──> Railway: PostgreSQL
```

The browser never calls the API directly, so no CORS origin has to be configured. The workers run inside the API process (`WORKER_CONCURRENCY`); there is no separate worker program. Run **one** API instance: rate limits are held in memory.

## Cost

| Platform | Plan | What to watch |
|---|---|---|
| Railway | New-account trial: $5 once, 30 days, no card. Then the Free plan ($5 a month, 0.5 GB per service, services sleep when idle) | A trial started now lasts past judging (1 to 8 January 2027). Set a usage alert. Do not add a card unless you accept charges |
| Vercel | Hobby, free | Non-commercial use only |

Sources: [Railway free plan and trial](https://docs.railway.com/pricing/free-plan), [Vercel Hobby](https://vercel.com/docs/plans/hobby).

| Railway limit | Trial (30 days, $5) | Free plan afterwards |
|---|---|---|
| Memory and CPU per service | 1 GB, 2 vCPU | 0.5 GB, 1 vCPU |
| Services | the two used here fit | one project, up to 3 |
| Database volume | 0.5 GB | 0.5 GB |
| Sleeps when idle | no | yes, after 5 to 10 minutes without outbound traffic |

A sleeping service also stops the workers, so do not rely on the Free plan during judging. When the trial's $5 or 30 days run out, services stop. Source: [Railway plans](https://docs.railway.com/pricing/plans), checked 29 December 2026.

## 0. Before you start

- The repository is published on GitHub and its `verify` workflow is green.
- Generate the deployment's secrets locally. `.env.hosted` is ignored by git.

```powershell
.\.venv\Scripts\python.exe scripts\make_env.py --demo --out .env.hosted
```

## 1. Railway: database

Create a project and add **PostgreSQL**. From the Postgres service's Variables tab, copy `DATABASE_PUBLIC_URL`. It is the owner's connection string: use it from your machine only, and never give it to the API service.

## 2. Migrate and create the restricted role (from your machine)

```powershell
$env:OWNER_DATABASE_URL = Read-Host "DATABASE_PUBLIC_URL"
$env:APP_DB_PASSWORD = .\.venv\Scripts\python.exe -c "import secrets;print(secrets.token_hex(24))"
.\.venv\Scripts\python.exe deploy\provision_db.py
$env:APP_DB_PASSWORD | Set-Clipboard    # paste it into Railway in step 3
```

The role `sentinel_app` can run the service and cannot create or drop objects, change or delete ledger entries, or switch off the triggers. [backend/tests/security/test_app_role.py](../backend/tests/security/test_app_role.py) tests this. Run the script again after any new migration.

The owner does not have to be a superuser: it needs `CREATEROLE` and to own the database. If the script fails, the database server's log may hold the failed statement with the password in it, so choose a new password.

## 3. Railway: API service

Add a service from the GitHub repository. Leave the root directory as the repository root, because the Dockerfile copies `backend/` and `eval/`.

| Variable | Value |
|---|---|
| `RAILWAY_DOCKERFILE_PATH` | `backend/Dockerfile` |
| `APP_ENV` | `demo` (production mode refuses simulators, by design) |
| `PROVIDER_MODE` | `sim` |
| `LLM_PROVIDER` | `simulator` |
| `SIMULATE_VT_429` | `true` |
| `AUTOCLOSE_PROFILES` | `eval/autoclose_profiles.json` |
| `DATABASE_URL` | `postgresql+asyncpg://sentinel_app:<APP_DB_PASSWORD>@${{Postgres.PGHOST}}:${{Postgres.PGPORT}}/${{Postgres.PGDATABASE}}` |
| `SENTINEL_API_TOKENS` | the line from `.env.hosted` |
| `HOST` | `0.0.0.0` (without it the API listens on 127.0.0.1 and the health check fails) |
| `PORT` | `8000` |
| `WORKER_CONCURRENCY` | `2` |
| `API_RATE_PER_MINUTE` | `2400` |
| `BENCHMARK_ENABLED` | `false` (a run clears the shared cache, quota and request log) |

The rate limit is counted per token name, and everyone who signs in with the viewer token shares it. One open command centre makes about 40 requests a minute, so the default of 240 refuses requests from the seventh viewer on.

Settings: healthcheck path `/readyz`, one replica, then generate a public domain for port 8000. Do not set any provider or model key.

`/readyz` answers 200 only when the database is reachable, at migration `0003`, and has the checkpoint tables.

## 4. Vercel: dashboard

Import the same repository. Set **Root Directory** to `frontend` (the framework is detected as Next.js) and add:

| Variable | Value |
|---|---|
| `API_URL` | `https://<the Railway domain>` |

Leave `COOKIE_SECURE` unset (it defaults to secure cookies).

## 5. Verify, which also fills in the demonstration data

Against the fresh database:

```powershell
$env:API_URL = "https://<the Railway domain>"
$env:WEB_URL = "https://<the Vercel domain>"
$env:SENTINEL_API_TOKENS = (Get-Content .env.hosted | Select-String '^SENTINEL_API_TOKENS=').Line.Split('=',2)[1]
.\.venv\Scripts\python.exe deploy\smoke_test.py
```

It must end with `every check passed`. Workers have no health endpoint: the BM-11 check is what shows they are running. Record the output, the deployed commit (Railway and Vercel both show it) and the time in [FINAL_RELEASE_REPORT](../submission/FINAL_RELEASE_REPORT.md).

A passing run leaves four synthetic cases for judges to read: one closed by policy, one with containment approved, two waiting.

After any restart or redeploy, check that the stored cases still verify. This sends nothing:

```powershell
.\.venv\Scripts\python.exe deploy\smoke_test.py --verify-only
```

## Choosing the platform and the model

| Option | For | Against |
|---|---|---|
| **Railway trial** (chosen) | No card. $5 for 30 days, so it lasts past judging. Services do not sleep | An account Railway cannot verify gets restricted outbound network access. After 30 days or $5 the services stop |
| Railway free plan | No card, $5 a month | 0.5 GB per service; services sleep when idle |
| Render free | No card | A web service sleeps after 15 minutes idle and takes about a minute to wake, which pauses the workers. Its free database expires after 30 days |

Sources: [Railway free plan and trial](https://docs.railway.com/pricing/free-plan), [Render free](https://render.com/docs/free).

The demonstration uses the **labelled simulator**, which needs no outbound network and no key. A hosted model is optional and **untested**: the existing `openai_compatible` adapter and schemas fit [Groq's strict structured outputs](https://console.groq.com/docs/structured-outputs) (for example `openai/gpt-oss-120b`), with `LLM_BASE_URL=https://api.groq.com/openai/v1` and the key set only in the platform's variables. It needs an account and key you create. Its published base [rate limits](https://console.groq.com/docs/rate-limits) for that model are 10 requests a minute and 100 a day, about 50 alerts a day at two model calls each. Alert content would leave your deployment; Groq says it [does not retain it by default](https://console.groq.com/docs/your-data), may log it for up to 30 days for reliability and abuse checks, and offers a zero-retention setting. Test it locally before using it, and use synthetic alerts only.

## Putting the data back

The ledger is append-only, so cases cannot be deleted one at a time. Reset the whole database and fill it again:

```powershell
.\.venv\Scripts\python.exe deploy\provision_db.py --wipe-all-data    # with the two variables from step 2
```

Then restart the API service and run step 5. `APP_DB_PASSWORD` must be the same value the service uses, or update the service.

## Judge access

- Give judges the **viewer** token only, in Devpost's private testing instructions if the form has them. Do not put any token in the repository, the video or a screenshot.
- A viewer can read cases, verify and replay ledgers, and see providers and benchmark results. A viewer cannot send alerts, decide cases or start a benchmark, and does not see raw alert payloads (the sample alerts are public in [eval/](../eval/)).
- Everyone using that token shares one limit: 2400 requests a minute with the setting in step 3, 240 without it.
- Never share the admin, analyst or ingest tokens. To revoke any token, change `SENTINEL_API_TOKENS` and redeploy.
- There is no database access from outside except the owner connection. Remove the database's public TCP proxy when you are not using it.

## After judging

Delete the Railway project and the Vercel project, or at least rotate the tokens.
