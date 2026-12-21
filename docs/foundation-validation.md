# Relay foundation validation

## Scope and design decisions

This record covers local engineering checks, not production certification or competition results. All approved planning documents were reviewed before initialization. Only whitespace on two blank lines in existing Markdown was normalized for Git. No pilot files were copied. No remote repository was created.

- The Python monolith has a factory, lifespan-managed async engine, typed settings, injectable health dependency, explicit transaction context and separate idle worker. Health uses a schema revision check. Database unavailability is a 503 and does not kill the process.
- Log output is allowlisted JSON with a generated correlation ID. Requests, URLs, exceptions, model data and raw provider bodies are not included. Interactive API docs and access logs are disabled. Readiness failures and unexpected HTTP errors expose generic messages.
- Migration 0001 creates tenant, brand, customer, shipment and NDR tables. Composite foreign keys prevent cross-tenant associations, unique constraints scope identifiers and timestamps use timezone-aware PostgreSQL types. Opaque fields are storage placeholders, not a completed encryption feature. No customer data is permitted yet.
- The React shell has routing, TanStack Query, a typed same-origin health adapter, error boundary, system theme, design tokens and a locally maintained shadcn-compatible Button with Radix Slot and class variance. The shadcn registry CLI is unnecessary at runtime. Recharts is locked for later use. No mock shipment records or dashboard counts appear.
- Both evaluator routes remain absent even with ENABLE_EVAL enabled. The [contracts](api-design.md) are unchanged. There is no TMS or model client implementation, action ledger, authentication, polling, write, scheduler, chat or analytics workflow.

## Environment and dependencies

Windows x64 build 26300, PowerShell Core 7.7.0, Git 2.43.0.windows.1. The initial workspace contained only docs and had no Git metadata. Python 3.12.3 and pip 24.0 were installed. System Node 24.4.1, npm 11.4.2 and pnpm 11.12.0 were detected. A project-local Node 24.24.0 was used for the compatible test runtime because jsdom 31.3.0 requires at least 24.15 on Node 24. Docker Desktop engine 28.1.1 and Compose 2.35.1 were available after starting Docker Desktop. No native PostgreSQL tooling was initially on PATH. The migration verification used PostgreSQL 18.7 in an isolated container on loopback with temporary storage.

| Area | Locked or selected versions |
|---|---|
| Backend | Python 3.12, uv 0.14.0, FastAPI 0.168.4, Uvicorn 0.58.0, Pydantic 2.14.4, pydantic-settings 2.16.4, HTTPX 0.29.0 |
| Database | SQLAlchemy 2.1.10, psycopg and binary 3.3.10, Alembic 1.20.1, PostgreSQL 18.7 |
| Python quality | pytest 9.2.0, Hypothesis 6.177.1, Ruff 0.17.8, mypy 2.5.0, pre-commit 4.7.0 |
| Browser | React, DOM and react-is 19.3.1, React Router 8.5.5, TanStack Query 5.108.9, Recharts 3.11.3, TypeScript 6.0.3, Vite 8.4.5, React plugin 6.3.1 |
| Styling | Tailwind and Vite plugin 4.3.5, Lucide React 1.94.0, Radix Slot 1.5.4, CVA 0.7.1, clsx 2.1.1, tailwind-merge 3.7.3 |
| Web quality | Vitest 5.1.2, jsdom 31.3.0, Testing Library React 16.3.3, jest-dom 8.0.0, ESLint 10.17.0, typescript-eslint 8.76.0, Prettier 3.10.3 |

Use [uv.lock](../uv.lock), [package.json](../frontend/package.json) and [package-lock.json](../frontend/package-lock.json) for exact resolutions. Confirmed package constraints using registry resolution and [Vite](https://vite.dev/guide/), [shadcn Vite setup](https://ui.shadcn.com/docs/installation/vite), [Tailwind](https://tailwindcss.com/docs/installation/using-vite), [FastAPI lifespan](https://fastapi.tiangolo.com/advanced/events/), [SQLAlchemy asyncio](https://docs.sqlalchemy.org/en/21/orm/extensions/asyncio.html), [uv sync](https://docs.astral.sh/uv/concepts/projects/sync/) and [PostgreSQL support](https://www.postgresql.org/support/versioning/). Python 3.12 uses the available native interpreter. TypeScript 6.0.3 is the compatible npm resolution with the lint tooling, superseding the provisional architecture pin. CI actions are pinned to reviewed release SHAs.

## Executed checks

Commands are normalized for PATH. The temporary test URL and random password are intentionally omitted. The [setup guide](../README.md) describes repeatable equivalents.

| Command or check | Local evidence |
|---|---|
| git status, git init -b main, git remote -v | New local main branch, configured identity retained, no remote |
| python -m venv .venv, project-local pip install of uv, uv sync --python 3.12, uv lock --check --offline, uv sync --locked --offline | 52 packages resolved including project, installed environment checked |
| docker run with postgres:18.7-alpine and temporary relay_test database | Readiness confirmed by pg_isready and actual database tests |
| alembic -c backend/alembic.ini upgrade head, current, check | Revision 0001 at head. No new upgrade operations detected. |
| alembic downgrade base, upgrade head, check with the same config | Disposable database rollback and re-upgrade succeeded without drift |
| python -m pytest -q | 6 passed, including a real PostgreSQL test covering UTC, uniqueness, foreign keys and rollback. One Starlette TestClient HTTPX deprecation warning. |
| ruff check backend, ruff format --check backend, mypy | Passed lint, 22 files formatted and 18 typed module files checked |
| python -m relay.worker, python -m relay.worker --health | Worker created heartbeat following database readiness. Health command exited successfully. |
| python -m relay and Vite on loopback | GET /health/live and /health/ready returned 200 with status ok and request IDs on 8000 and through 5173. Frontend HTML returned 200. Temporary servers stopped after checks. |
| Vitest run with one thread | 2 component tests passed after waiting for both independent probes to settle. Initial fork worker timed out on this host. |
| TypeScript noEmit, ESLint, Prettier check, Vite build | Type checking, lint, formatting and production asset generation succeeded. |
| docker compose --env-file .env.example config --quiet | Exit 0. Development configuration parsed with placeholder values only. |
| npm ci --prefer-offline --no-fund --no-audit, npm run check in frontend | Clean install of 320 packages on Node 24.24.0. Full check exited 0, including both component tests and the Vite production build. |
| docker compose build api frontend | Both final images built. Initial DNS failures required retries. Tightening the Docker context excluded host node_modules and fixed a cross-platform build failure. |
| docker compose -p relaycheck7e11 up -d --no-build --wait | Isolated validation project using the final frontend image retagged for that project. Migration exited 0. Database, API, worker and frontend all healthy. GET /, /health/live and /health/ready through Nginx on port 18080 returned 200. |
| uv run --locked pre-commit run --all-files | All four local lint and formatting hooks passed. |
| Git index review and git diff --cached --check | 81 files inspected for credentials, binary data, private files and generated artifacts. Fixed two pre-existing whitespace findings. |

### Host findings

The default web port was moved from 8080 to 18080 because another service was already using 8080. The initial Docker internal-only database network prevented native loopback access. A dedicated bridge now permits the loopback mapping while the API and worker share the private database network. The original Compose worker probe imported the application and exceeded eight seconds under load. Its replacement checks the same heartbeat with only Python standard library calls. The final stack passed after these changes.

The Windows embedded PostgreSQL fallback was initialized while Docker Hub downloads were unreliable. It was not used as evidence for migration results. All six backend tests ran with the disposable Docker PostgreSQL 18.7 database. Local validation tools and temporary database files are excluded from Git under .local.

## Limits

GitHub-hosted CI, browser visual validation, production hosting, external sandbox calls and business workflows were not tested. The frontend-to-backend check exercised HTTP through the running Vite proxy. Component tests used controlled responses. Neither is an end-to-end browser test. There was no remote publication. Before real ingestion, validate the sandbox's authorization, response schema and quota behavior, implement tenant isolation and privacy controls, and keep integration tests separate from live data.
