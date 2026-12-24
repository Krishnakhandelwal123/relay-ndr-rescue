# Relay · Dellivery NDR Rescue

Relay helps a delivery desk recover failed cash-on-delivery shipments through a WhatsApp-style web chat. The pilot aims to lower return-to-origin from 31% to below 24% in four weeks, achieve over 70% successful re-attempts and keep median resolution below two hours. These targets require delivery evidence beyond a confirmed booking.

**Competition release candidate** · [Deploy](docs/deployment-guide.md) · [Validation](docs/deployment-validation.md) · [Operations](docs/operations-runbook.md) · [CI runs](https://github.com/Krishnakhandelwal123/relay-ndr-rescue/actions/workflows/ci.yml)

No public application URL has been verified. Use the local instructions below. Operator access requires private provisioning. Never paste a sandbox key into the chat.

## How Relay works

```mermaid
flowchart LR
    Browser[React desk and chat] --> Edge[Caddy HTTPS and Nginx]
    Judges[Evaluator] --> Edge
    Edge --> API[FastAPI]
    API --> Agent[Language and policy checks]
    Worker[Polling and recovery worker] --> Agent
    Agent --> DB[(PostgreSQL ledger and conversations)]
    Agent --> TMS[Official sandbox]
    Worker --> TMS
```

Python 3.12, SQLAlchemy, psycopg and Alembic back the API and worker. React, TypeScript and Vite power the UI. Docker Compose runs the services. The desk filters cases, displays timelines and metrics, and supports human takeover and brand settings. The agent handles English, Hindi, Hinglish and Tamil, revises proposals before confirmation, checks pincodes, suppresses STOP and reconciles uncertain writes. Voice and real customer outreach are disabled.

## Automated evaluator

The release proxy forwards these routes to the real sandbox path when enabled. No operator login is required. Replace placeholders privately. Treat conversation IDs as secrets. Each response follows completion of applicable action and verification processing. Inspect the sandbox for confirmed effects. An unresolved operation can require review.

`POST /api/eval/conversations`

Request
```json
{"awb": "...", "tms_api_key": "..."}
```
Response
```json
{"conversation_id": "...", "messages": [{"text": "..."}]}
```

`POST /api/eval/conversations/{id}/messages`

Request
```json
{"text": "..."}
```
Response
```json
{"messages": [{"text": "..."}]}
```

## Results and limitations

The last complete deterministic replay scored 300/300 rows across 168 distinct input groups with 152/152 field checks. The team had seen the samples. A repeat during a host clock jump scored 293/300. Separate challenge and transfer runs scored 94/100 and 31/32. These local tests used simulated transport. They do not estimate hidden-test accuracy, actual rescues or live model costs. No funded LLM or voice integration was validated.

## Synthetic demonstration

![Recovery overview with generated activity](docs/screenshots/overview.png)
![Operator reviewing a synthetic case](docs/screenshots/workspace.png)
![Tamil customer chat with synthetic data](docs/screenshots/tamil.png)

## Competition release review

Read the [test record](docs/final-testing-report.md), [security review](docs/security-audit.md), [performance measurements](docs/performance-report.md), [evaluation results](docs/evaluation-results.md) and [38-requirement release decision](docs/release-readiness.md). The dashboard contains a deterministic, simulated-transport regression report. Historical milestone reports retain their original scores. Public application hosting is pending.

Use the [demo instructions](docs/frontend-implementation-validation.md#local-demonstration) with a fresh disposable database. Open the served [desk](http://127.0.0.1:5173/ops) with the locally configured passphrase. Opening frontend/index.html from disk cannot run the app. Stop Vite before npm ci on Windows to release native modules.

Relay pairs a multilingual customer chat with an authenticated operations desk for delivery recovery. Browser actions use the same policies and operation ledger as the agent. No external customer messaging is enabled.

## Frontend milestone

See [frontend validation and local demonstration](docs/frontend-implementation-validation.md) for the isolated synthetic journey, operator provisioning, metrics and test evidence. Apply migration **0005**. An empty database has no default login. The desk lives at `/ops`, and a lead can issue a single-use invitation to `/chat`. The Vite and Nginx proxies allow browser API routes and health checks. For local development use the separate FastAPI origin. The release proxy exposes the two evaluator paths on the same HTTPS origin.

## Conversation milestone

Read the [agent validation report](docs/agent-implementation-validation.md) for the evaluator contract, private replay results and limitations. Migrate to head and follow native development below. Use a separate sandbox database. Set ENABLE_EVAL=true and supply the same stable TMS_VAULT_HEX (32 random bytes as 64 hex characters) to the API and worker. Keep secrets in the environment. The evaluator supplies its own TMS key, so leave TMS_WORKER_ENABLED=false for this mode. Use the FastAPI origin directly.

The two POST paths are `/api/eval/conversations` and `/api/eval/conversations/{id}/messages`. They need no browser session. Keep evaluation disabled outside isolated testing. Set AI_PROVIDER=local to force deterministic processing. AI_PROVIDER=openai enables constrained interpretation with OPENAI_API_KEY and AI_MODEL (default gpt-5.4-mini). Missing credentials select local interpretation. Follow [the private replay instructions](evaluation/README.md) to reproduce the fallback benchmark.

## TMS milestone

Read the [TMS integration and validation record](docs/tms-integration-validation.md) before activating a worker. Use a dedicated sandbox key, stable tenant UUID and a separate secret for encrypted fields. Keep those values out of the browser, Git and shell history. The native worker can poll and reconcile without the frontend. Compose passes configured TMS settings to backend containers only and leaves polling disabled.

Run the database-backed reliability suite with the disposable test configuration described below. The automated suite uses an HTTPX simulator and never calls the hosted sandbox. Ingestion does not send chat messages. Shipment actions require a trusted internal authorization. Only guarded sandbox flows may initiate changes.

## Start with Docker Compose

Use Docker Desktop or Docker Engine with Compose v2+, Linux containers and internet access for the initial build. From the repository root, copy the example once. On PowerShell use `Copy-Item .env.example .env`, on Linux use `cp .env.example .env`. Do not replace an existing local configuration. In the ignored file set both occurrences of `replace_me` to the same long, random URL-safe value, for example 32 random hex characters. Use local-only credentials.

```sh
docker compose config --quiet
docker compose build api frontend
docker compose up -d --no-build --wait
docker compose ps
```

Open [Relay](http://127.0.0.1:18080). The frontend proxies [API health](http://127.0.0.1:18080/health/live) and [database readiness](http://127.0.0.1:18080/health/ready). The API also listens on loopback port 8000. The database listens on loopback port 5432. Check for local port conflicts first. Set RELAY_WEB_PORT in .env to change the frontend host port. The single migration job must finish before the API and worker start. Migration, API and worker share the same backend image. A successful migration container exits normally. Worker health uses its own heartbeat after a successful database probe.

```sh
docker compose logs --tail 50 migrate api worker
docker compose run --rm migrate alembic -c backend/alembic.ini current
docker compose down
```

The named PostgreSQL 18 volume persists across restarts. The initialization password applies only when the volume is new. Do not remove a volume with valuable data or use this development Compose stack as a deployment.

## Native development

Use Python 3.12, uv 0.14.0 and Node 24.24.0 with npm 11. The installed jsdom requires Node 24.15+ on this LTS line. Use a local PostgreSQL instance or start just the database via `docker compose up -d --wait db`. If Docker is unavailable, provision a local database named relay with a role that owns only the development database and update DATABASE_URL accordingly.

Install uv through your Python tooling if needed. From the root run:

```sh
uv sync --locked
npm --prefix frontend ci
```

Explicitly select development to enable reading the ignored root .env. On Windows PowerShell:

```powershell
$env:RELAY_ENV = 'development'
$env:PYTHONPATH = "$PWD\backend"
uv run alembic -c backend/alembic.ini upgrade head
uv run alembic -c backend/alembic.ini check
uv run python -m relay
```

On Linux or macOS:

```sh
export RELAY_ENV=development PYTHONPATH="$PWD/backend"
uv run alembic -c backend/alembic.ini upgrade head
uv run alembic -c backend/alembic.ini check
uv run python -m relay
```

In a second terminal, set the same development and PYTHONPATH variables and run `uv run python -m relay.worker`. Check the worker from another configured terminal with `uv run python -m relay.worker --health`. Run `npm --prefix frontend run dev` in a separate terminal without application secrets. Open [Vite](http://127.0.0.1:5173). Requests to /health/ use the Vite proxy. The native Python launcher uses a selector loop for psycopg on Windows. Stop development servers with Ctrl+C.

## Checks

```sh
uv run ruff check backend
uv run ruff format --check backend
uv run mypy
uv run pytest backend/tests/unit
npm --prefix frontend run check
docker compose --env-file .env.example config --quiet
uv run pre-commit install
uv run pre-commit run --all-files
git diff --check
```

The frontend check covers ESLint, Prettier, Vitest, TypeScript and a production build. Run `npm --prefix frontend run format` and `uv run ruff format backend` to format. Keep uv and npm available on PATH for Git hooks. Lockfiles are committed. For intentional dependency changes update the relevant manifest and regenerate with uv lock or npm install in frontend, then repeat the checks.

### Disposable integration tests

Use a separate database ending in _test. With the local Compose database already started, create it once with `docker compose exec db createdb -U relay relay_test`. In a separate shell set RELAY_ENV to test and DATABASE_URL to the PostgreSQL psycopg URL of that database. In PowerShell, use the following with an ignored local .env configured as above. This reads the URL without printing it.

```powershell
$env:RELAY_ENV = 'test'
$env:DATABASE_URL = ((Get-Content .env | Where-Object { $_ -like 'DATABASE_URL=*' }) -replace '^DATABASE_URL=', '') -replace '/relay$', '/relay_test'
uv run alembic -c backend/alembic.ini upgrade head
uv run alembic -c backend/alembic.ini current
uv run alembic -c backend/alembic.ini check
uv run pytest
```

Outside test mode integration tests skip. Never run a downgrade on a shared database. On a disposable empty test instance only, `uv run alembic -c backend/alembic.ini downgrade base` drops all tables including suppression and action history. Reapply head before the next test. For future migrations generate a revision with `uv run alembic -c backend/alembic.ini revision --autogenerate -m "describe change"`, inspect the migration and update the readiness revision check.

## Boundaries

- backend/relay contains API, worker, configuration, domain, policy, application, integration, intelligence, security and persistence boundaries. Empty business modules intentionally contain no behavior. backend/migrations holds the frozen schema. evaluation is reserved for private runs.
- frontend/src contains the React desk, customer chat, shared primitives and typed HTTP adapters. Never expose private values through VITE_ variables.
- Production requires a credentialed postgresql+psycopg URL with sslmode=verify-full. Only development loads .env. Test requires an explicit _test database. ENABLE_EVAL defaults to false and leaves both evaluator paths unregistered.
- Store no real data. The current transport layer protects sensitive identifiers and payloads and records suppression. Before real outreach, complete tenant authorization, row policies, key rotation, consent enforcement and retention review. A health check is not a security certification.
- Keep the pilot pack outside the repository. Never add raw fixtures, private credentials or database dumps.

Read the [validation record](docs/foundation-validation.md), [architecture](docs/architecture.md), [database plan](docs/database-design.md), [security design](docs/security-design.md) and [roadmap](docs/implementation-roadmap.md).
