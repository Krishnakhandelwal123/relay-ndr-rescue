# Relay technical architecture • provisional review

**Decision requested** — Approve a modular monolith with a FastAPI request process and a background process running the same package against PostgreSQL. This document reviews the supplied diagram. No implementation, deployment, benchmark or approval is implied.

Read with the [discovery note](discovery.md), [requirements](requirements.md), [risk register](assumptions-and-risks.md), [dataset audit](dataset-analysis.md) and [TMS reference](tms-contract.md). The [agent design](agent-design.md) is the review gate before implementation.

## What changes in the supplied diagram

Keep both web clients, FastAPI, the orchestrator, multilingual interpreter, policy gate, write-back executor, ingestion, worker and PostgreSQL. Treat boxes as responsibilities within one release. The drawing leaves the following decisions open.

- TMS → ingestion represents returned data. Relay actively polls. Even a working webhook cannot ensure coverage.
- The interpreter returns typed evidence to the orchestrator. Policy alone authorizes actions. All callers, including operators, must use the same validation and operation ledger. Neither a model nor a browser holds TMS credentials.
- The worker executes scheduled commands through the same modules as the API. It also recovers interrupted turns and reconciles uncertain writes. Critical evaluator work runs inline with durable checkpoints.
- Chat, console and evaluator are separate trust boundaries. PostgreSQL stores suppression, conversation state, audit history, job leases and per-key rate accounting shared across processes.
- STOP gets one same-interaction acknowledgment in the evaluation design per the technical brief and the 15 gold examples. This revises the provisional zero-reply assumption in A7 and M6.3 for evaluation only. Disable acknowledgment for real outreach pending client sign-off.

## Components and data flow

```mermaid
flowchart TB
  subgraph Clients
    Chat[Customer chat]
    Ops[Operations console]
    Eval[Automated evaluator]
  end
  subgraph Deployment[One release behind HTTPS]
    Web[React static assets and FastAPI routes]
    Guard[Session, tenant and evaluator gates]
    Worker[Worker and due job claims]
    Intake[Poll and deduplicate]
    Desk[Takeover and reporting]
    Turn[Conversation state machine]
    Mask[Local privacy filter]
    Policy[Deterministic rules and brand policy]
    Exec[Confirmed action executor]
    Client[Shared TMS client and quota]
    DB[(PostgreSQL)]
    Audit[Event and cost recording]
    Chat & Ops & Eval --> Web --> Guard
    Guard --> Turn & Desk
    Desk --> Turn
    Guard -->|sandbox AWB| Intake
    Worker --> Intake & Turn & Exec
    Intake --> Client
    Intake -->|persist and enqueue| DB
    DB -->|leased jobs| Worker
    Turn --> Mask
    Turn --> Policy
    Policy -->|pin lookup| Client
    Policy -->|authorized operation| Exec
    Exec --> Client
    Desk & Turn & Exec & Client --> DB
    Turn & Exec --> Audit --> DB
  end
  subgraph External
    Model[Approved model endpoint]
    TMS[Dellivery sandbox]
    Monitor[Sanitized telemetry sink]
    IDP[Operator identity provider]
  end
  Guard <-->|operator identity| IDP
  Mask -->|redacted tokens only| Model
  Model -->|untrusted intent| Turn
  Client <-->|Bearer HTTPS| TMS
  Audit -->|aggregates| Monitor
```

PostgreSQL connections and function calls are internal. Browsers access only their allowed routes. The server renders approved chat templates into a durable web inbox. This simulates outbound chat acceptance. It cannot prove a recipient saw the message. Operators refresh the active queue every five seconds with TanStack Query and immediately invalidate affected views on mutations. No broker, external workflow service, separate vector store or model-generated tools.

## Selected stack and compatibility evidence

Snapshot taken 21 December 2026. Linked public npm latest tags and PyPI stable metadata supplied package versions and declared constraints. These are proposed pins for review. Lock resolution, binary wheels, browser installation and a clean build remain untested. Recheck advisories and lock exact transitive versions and container digests at implementation.

| Layer | Proposed selection and evidence | Compatibility and trade-off |
|---|---|---|
| Browser build | [Node 24.24.0 LTS](https://nodejs.org/dist/latest-v24.x/), [TypeScript 7.1.2](https://www.npmjs.com/package/typescript/v/7.1.2), [Vite 8.4.5](https://www.npmjs.com/package/vite/v/8.4.5), [React plugin 6.3.1](https://www.npmjs.com/package/@vitejs/plugin-react/v/6.3.1) | Node 24 satisfies [Vite](https://vite.dev/guide/) and Vitest. Plugin declares Vite 8. Use a static SPA with independent type checking. SSR has no pilot requirement. |
| UI | [React](https://www.npmjs.com/package/react/v/19.3.1), [DOM](https://www.npmjs.com/package/react-dom/v/19.3.1) and [react-is](https://www.npmjs.com/package/react-is/v/19.3.1) 19.3.1, [types 19.3.4](https://www.npmjs.com/package/@types/react/v/19.3.4), [Query 5.108.9](https://www.npmjs.com/package/@tanstack/react-query/v/5.108.9), [Recharts 3.11.3](https://www.npmjs.com/package/recharts/v/3.11.3) | Both libraries accept React 19. Query handles freshness, Recharts supports cohort trends. Start with accessible counts and tables if charting costs time. |
| Styling | [Tailwind](https://www.npmjs.com/package/tailwindcss/v/4.3.5) and [Vite integration](https://www.npmjs.com/package/@tailwindcss/vite/v/4.3.5) 4.3.5, [shadcn CLI 4.24.1](https://www.npmjs.com/package/shadcn/v/4.24.1) | Plugin accepts Vite 8. Follow [Vite setup](https://ui.shadcn.com/docs/installation/vite), review only needed components and keep source locally. No runtime registry access. |
| API | [CPython 3.14.11](https://www.python.org/downloads/), [FastAPI 0.168.3](https://pypi.org/project/fastapi/0.168.3/), [Uvicorn 0.58.0](https://pypi.org/project/uvicorn/0.58.0/), [Pydantic 2.14.4](https://pypi.org/project/pydantic/2.14.4/), [HTTPX 0.29.0](https://pypi.org/project/httpx/0.29.0/) | Choose maintained 3.14 over newer 3.15.3 for wheel maturity. All selected Python packages permit 3.14 in metadata. FastAPI requires Pydantic ≥2.9. Async I/O suits external waits. Strict models protect boundaries. |
| Persistence | [PostgreSQL 18.7](https://www.postgresql.org/support/versioning/), [SQLAlchemy 2.1.10](https://pypi.org/project/SQLAlchemy/2.1.10/) with asyncio extra, [psycopg 3.3.10](https://pypi.org/project/psycopg/3.3.10/), [Alembic 1.20.1](https://pypi.org/project/alembic/1.20.1/) | Supported 18 line over newly released 19.0. Alembic requires SQLAlchemy ≥2.0. Use [psycopg dialect](https://docs.sqlalchemy.org/en/21/dialects/postgresql.html) with async requests and a separate migration process. Verify driver wheels and host support. |
| Security and observations | [cryptography 51.0.1](https://pypi.org/project/cryptography/51.0.1/), OpenTelemetry [API](https://pypi.org/project/opentelemetry-api/1.46.2/) and [SDK](https://pypi.org/project/opentelemetry-sdk/1.46.2/) 1.46.2 | Matched API and SDK as required. Manual allowlisted spans reduce accidental capture. Use platform identity and managed keys. |
| Verification | [pytest 9.2.0](https://pypi.org/project/pytest/9.2.0/), [Hypothesis 6.177.1](https://pypi.org/project/hypothesis/6.177.1/), HTTPX [MockTransport](https://www.python-httpx.org/advanced/transports/), [Vitest 5.1.2](https://www.npmjs.com/package/vitest/v/5.1.2), [Playwright Test 1.66.1](https://www.npmjs.com/package/@playwright/test/v/1.66.1) | Vitest accepts Node 24 and Vite 8. Playwright accepts Node ≥20. Use its matching browser builds. Verify HTTPX transport behavior in CI. |
| Packaging | [Docker Engine 29.10.2](https://docs.docker.com/engine/release-notes/29/), [Compose 5.8.1](https://github.com/docker/compose/releases/tag/v5.8.1), [GitHub Actions](https://docs.github.com/en/actions) | Compose for local integration, a managed always-on HTTPS service for judging. Engine and Compose are host tools. Verify Compose config on the target runner. Pin third-party actions by reviewed commit. |

## Can the 30-minute goal be met?

The [TMS contract](tms-contract.md) allows 30 calls/minute/key. A 30-minute interval gives **900 calls at best**. The following are budget calculations, not measured throughput. All work on the same key competes. The evaluator may bring its own key. Do not create extra keys to bypass limits.

| Scenario | Calls and feasibility |
|---|---|
| One snapshot of 2,000 matching open cases | 40 pages × 50 rows. At 30 calls/minute budget about 80 seconds, or four minutes with ten calls/minute dedicated to ingestion. Network waits and retries can extend either. |
| A separate shipment read per opening | 40 + 2,000 = 2,040 calls, **68 minutes** at full quota before any other traffic. At most 860 additional calls fit after a single scan. This path cannot meet the burst SLA. |
| Proposed steady allocation | Reserve 10/min for polls, 16/min for interactive work and 4/min for reconciliation or transient failures. Seven full scans plus 20 pages over 30 minutes at full polling share. STOP takes the next available permit. Charge every retry. |
| Interactive throughput | At 16/min there are 480 calls in 30 minutes. A fresh status read, write and verification consume three per decision, at most 160 such actions. Adding one serviceability check gives at most 120 address actions. Each evaluator AWB lookup and any repeated lookup further reduce this. |

**Conditional feasibility.** With complete, current feed data, a usable contact identity, local suppression knowledge and permission to open without a detail read, use deterministic local openings. For simultaneous fresh events discovered by minute four, 2,000 / 1,560 seconds ≈ 1.29 accepted inbox openings/second if processing starts then. A conservative eight-minute discovery allowance for a moving scan raises that to 1.52/s. Test at ≥2/s sustained plus a competing interactive workload. A shifting page set, late feed, old attempts, throttling or unverified suppression may invalidate the allowance. A scan is no completeness guarantee. If essential fields are absent, block unsafe contact and request a richer feed or higher capacity. Never count queued work as an accepted send. Full simultaneous TMS resolution for 2,000 cases is infeasible on one key.

## Review guide

- [Agent and policy](agent-design.md) defines exactly what the model may see and propose.
- [Module lifecycles](low-level-design.md), [storage](database-design.md), [HTTP](api-design.md) and [security](security-design.md) describe consistency and failure limits.
- [Decisions](decisions/README.md), [acceptance map](testing-strategy.md) and [delivery order](implementation-roadmap.md) record trade-offs, gates, effort and residual risks.
