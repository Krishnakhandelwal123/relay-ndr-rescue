# Relay · Dellivery NDR Rescue

Engineering foundation and TMS integration for the five-day delivery recovery pilot. The current UI checks real API and PostgreSQL readiness. Typed TMS access, polling and write recovery are internal and disabled by default. No customer workflow, evaluator handler, LLM or outbound messaging channel is enabled.

## TMS milestone

Read the [TMS integration and validation record](docs/tms-integration-validation.md) before activating a worker. Upgrade the database through revision 0003. Use a dedicated sandbox key, stable tenant UUID and a separate secret for encrypted fields. Keep those values out of the browser, Git and shell history. The native worker can poll and reconcile without the frontend. Normal Compose startup does not inject sandbox secrets.

Run the database-backed reliability suite with the disposable test configuration described below. The automated suite uses an HTTPX simulator and never calls the hosted sandbox. Ingestion does not send chat messages. Shipment actions require a trusted internal authorization. No public mutation route exists.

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
- frontend/src contains the status shell, local shadcn-style primitives and typed health adapter. Browser code has no secret-bearing environment variables. Never expose private values through VITE_ variables.
- Production is the fail-closed default and requires an explicit credentialed postgresql+psycopg URL with sslmode=verify-full. Only development loads .env. Test uses an explicit _test database. ENABLE_EVAL defaults to false and does not register routes even when true.
- Store no real data. The current transport layer protects sensitive identifiers and payloads and records suppression. Before real outreach, complete tenant authorization, row policies, key rotation, consent enforcement and retention review. A health check is not a security certification.
- Keep the pilot pack outside the repository. Do not publish a remote until eligibility and account configuration are confirmed.

Read the [validation record](docs/foundation-validation.md), [architecture](docs/architecture.md), [database plan](docs/database-design.md), [security design](docs/security-design.md) and [roadmap](docs/implementation-roadmap.md).
