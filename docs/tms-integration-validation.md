# Relay TMS integration • implementation and evidence

This milestone implements the transport portion of [the requirements](requirements.md#tms-milestone-evidence) on top of foundation commit 46b463e. The [published sandbox](https://d2fx6o52qv8n2b.cloudfront.net/) was reread and matched the [v1.1 inventory](tms-contract.md#published-inventory). No public shipment mutation route, customer conversation, webhook registration, messaging integration or remote deployment was added.

## Architecture and boundaries

- [TMS](../backend/relay/integrations/tms.py) owns one pooled HTTPX AsyncClient per tenant context, fixed HTTPS origin, no redirects, Bearer auth, request IDs and strict Pydantic projections. Open it in an async context. Connection, pool and I/O timeouts are 3, 2 and 8 seconds. Defaults for an entire ordinary call and polling call are 30 and 80 seconds respectively. Cancellation propagates.
- [Limiter](../backend/relay/persistence/quota.py) stores a SHA-256 fingerprint of a high-entropy credential and enforces a one-to-one key and local tenant binding. All processes must share the same PostgreSQL database. No raw API key is persisted in the quota records. A rotation requires a controlled binding change after draining outstanding work.
- [Intake](../backend/relay/application/ingestion.py) acquires a 90-second renewable lease per tenant and feed, then commits each page's upserts, timeline and next page together. Monotonically increasing generation numbers fence prior pollers. It follows next_page through null, rejects nonsequential cursors and resumes at a failed page. Poll calls have configurable page and time budgets. A repeated completed scan begins at page one. An explicit closed observation cannot be reopened by an old open page. Same-shipment NDRs retain separate identity. Conflicting associations fail the entire page for investigation.
- AWB and NDR values are recoverable from purpose-bound AES-GCM envelopes. Lookup tags are tenant-scoped HMACs. Contact numbers are used for matching and suppression but never stored as plaintext. The minimized ingestion schema omits customer names, remarks, full addresses and items. Unknown preferred language stays null. An existing shipment anchors the tenant secret so an incorrect key fails closed. The secret must remain stable across workers and restarts.
- [Policy handoff](../backend/relay/policy/transport.py) accepts a trusted internal AuthorizedAction with scoped NDR, confirmation ID, expiry, explicit confirmation and immutable typed change. The future agent must prove the authority and bind the latest displayed revision. A typed object alone cannot verify identity. Never expose this object for arbitrary browser submission.
- [Ledger](../backend/relay/application/ledger.py) owns all five shipment mutations. It checks date eligibility in Asia/Kolkata at preflight and dispatch, checks current NDR and shipment state, verifies final pincode serviceability before address writes and records opt-out suppression at local acceptance before any remote call. Repeated STOP and other shipments of that customer consult the same local suppression. Future senders must check the flag inside their own delivery transaction. There are no senders in this milestone.
- [Transport health](../backend/relay/application/transport_health.py) returns safe tenant-level quota, cooldown, failure count, last success, latest complete open scan, cursor and unresolved counts. It reads local state only. No public multi-tenant health or admin API was exposed. Worker heartbeat covers the database loop, not remote availability.

## Database and quota

Migration **0002_budget** adds tms_budget and tms_permit. Migration **0003_transport** adds tms_scan, tms_operation, transport_event, suppression timestamp, encrypted NDR ID, preferred language and a composite NDR identity constraint. The readiness probe expects 0003. Authorization uniqueness is tenant-scoped. A partial unique index excludes competing unresolved business operations on a shipment while permitting opt-out. A PostgreSQL trigger rejects changes to sealed identity, consent expiry, payload or idempotency key.

A short transaction locks the key's budget row, reads database wall time, expires 60-second-old permits and admits at most 30 attempts. Polls can occupy only 10 slots, leaving 20 shared by interactive reads, writes and verification. This is an admission ceiling, not guaranteed latency or a guarantee about provider arrival order. A crashed reservation remains spent. The implementation uses a rolling window with bursts rather than the earlier proposed uniform spacing. Unknown outside traffic may still cause 429s.

A 429 advances the shared cooldown to at least Retry-After, supporting seconds or HTTP dates with a 60-second fallback. Backoff and network waits occur outside transactions. Reads have four attempts with exponential backoff and up to 25% jitter. Authentication, missing resources, validation and conflicts are classified separately and never blindly retried. Error bodies and credential-bearing request objects are excluded from operational logs. Polling uses 50 records per page and does not read individual shipments. A complete static 2,000-event sweep needs 40 admissions, or four polling windows at full share. Feed completeness and customer outreach latency remain separate business questions.

## Durable execution

| State | Meaning and recovery |
|---|---|
| pending | Sealed payload, authorization, stable UUID key, correlation ID and creation event committed. A worker can resume before any network mutation. |
| executing | Claim acquired using row locking and generation fencing. Baseline, dispatch time, attempt count and event committed before the POST. Expired dispatch claims enter evidence recovery. |
| verification_required | A success response, ambiguous error or interrupted dispatch requires independent reads. No terminal success follows from HTTP status alone. |
| verified | Current fields and exactly one matching new timeline event after the prior prefix establish the observed effect. An already opted-out shipment can be satisfied by its existing authoritative flag. |
| rejected | Invalid consent window, closed local state, unsupported pincode or known validation rejection blocks the action. |
| manual_review | Conflict, unprovable effect, insufficient evidence or exhausted verification. Keep competing bookings blocked. Staff intervention is required. |

An execution deadline of 85 seconds fits inside the 100-second claim. Repeated submission of the same authorization and payload returns its existing operation. Changed bytes under the same authorization fail. Preflight rejects ambiguous open NDRs and rechecks source identity. A connection-establishment failure or explicit throttle permits up to three dispatch attempts with identical bytes and key, fresh checks and jitter. Timeouts after sending, 5xx, malformed replies and process loss are ambiguous. Read the current shipment up to three times, with 5 and 20 second waits after inconclusive evidence subject to the deadline. Do not replay an ambiguous POST on an absent or stale read. A claim that expires before any dispatch can be resumed.

A booking requires the same date, slot and matching new event detail. Address changes require the requested fields, including landmark, plus an address event. RTO requires the status and reason. Prepaid requires a COD-to-prepaid transition with payment evidence and does not imply money was received. Opt-out requires the flag and corresponding event on a newly applied change. Unexpected competing state changes require review. Stored evidence is a digest, with an encrypted preflight baseline for recovery. Timeline events use internal identifiers and bounded reason codes. Repeated feed entries produce one duplicate marker per NDR instead of an event per sweep.

## Hosted observations • disposable tenant only

These checks are separate from the simulated faults. A single disposable tenant was created. All authenticated probes went through the shared PostgreSQL limiter. The first schema probes used a temporary HTTPX harness, and the typed application client subsequently ran its own page reads and a full ledger reschedule. No sample customer transcripts or production credentials were used.

| Path under /v1 | Sanitized observed result |
|---|---|
| POST sandbox/tenants | Returned tenant_id, api_key and ndr_events. Provisioning was a validation step outside the runtime adapter. |
| GET ndr | HTTP 200. Object with data array, integer page, per_page, total and integer or null next_page. First two pages had 50 rows. A paced open scan after synthetic fixture creation reached null on page 41 with 2,005 distinct IDs. This is a post-fixture observation, not a revision of the 2,000-record pilot dataset. |
| GET ndr with awb | Same envelope with per-record status. Open status was observed before a booking and closed after a confirmed reschedule. Page-list records need not carry status. |
| POST sandbox/ndr | HTTP 201. Flat synthetic NDR with string AWB, NDR ID, brand, reason code, UTC attempted_at, integer attempt_no, customer, address and items. Used only for disposable fixtures. |
| GET shipments/{awb} | HTTP 200. String awb, brand, status and payment_mode, integer cod_amount, address object, nullable next_attempt, boolean opted_out and timeline array. Each event had at, event and detail strings. Initial status NDR and event DELIVERY_FAILED. |
| GET pincodes/{pincode} | HTTP 200. String pincode and boolean valid and serviceable. Positive serviceability was checked before address correction. |
| POST shipments/{awb}/reattempt | HTTP 200. Same key and identical request sent twice on one new fixture. Independent reads showed an unchanged two-event timeline after replay with one REATTEMPT_SCHEDULED event. Date, slot and synthetic note were reflected. A second fresh fixture using Ledger.submit and execute reached verified with one dispatch, one reconciliation check and one scheduling effect. |
| POST shipments/{awb}/address | Separate fixture. HTTP 200. Read-back showed ADDRESS_UPDATED and matched all four requested fields. Status remained NDR. |
| POST shipments/{awb}/rto | Separate fixture. HTTP 200. Read-back showed RTO_CONFIRMED and the submitted reason in the new event. |
| POST shipments/{awb}/opt-out | HTTP 200 followed by a 500 on the first fixture's read. No success was inferred from that first response. A separate fresh fixture showed opted_out true and CUSTOMER_OPTED_OUT. |
| POST shipments/{awb}/payment-mode | Adapter and simulated tests only. The client says this can trigger payment-link delivery. No hosted payment switch or outbound communication was requested during validation. |
| POST webhooks | Excluded by instruction. No registration, callback or listener. |

Observed write responses included awb, status, next_attempt, address, payment_mode, payment_link and opted_out. The adapter discards unnecessary fields. A 500 carried an error object with code and message. No real 429 was forced and no failure injection targeted the provider.

## Executed checks

The regression suite uses HTTPX MockTransport, fixed business dates and a disposable PostgreSQL 18 instance. The database clock governs real leases and quota. The page test ages test-only permits to advance the rolling window. No hosted endpoint participates in these tests.

| Exercise | Result |
|---|---|
| `uv sync --locked --offline` and `python -m pytest -q --tb=short --maxfail=3` | Locked dependencies verified. 40 tests passed, with one Starlette deprecation warning about the foundation TestClient using HTTPX. |
| PostgreSQL migrations | Upgraded through 0003. On a second empty database, upgraded to head, ran Alembic check, downgraded to base, upgraded again and repeated check. Both checks found no schema drift. Current revision was 0003. |
| `ruff check backend`, `ruff format --check backend`, `mypy` | Clean lint and formatting across 35 files. Static typing passed for 25 source files. |
| `npm --prefix frontend run check` | Type checking, lint, formatting, both frontend tests and the production build passed. |
| `uv run --locked pre-commit run --all-files` and `git diff --cached --check` | All four hooks and whitespace checks passed. |

- [PostgreSQL integration tests](../backend/tests/integration/test_transport.py) cover 2,000 synthetic NDRs over 40 pages, interrupted page 3, resumption, repeated scans, competing pollers, multiple NDRs per AWB and tenant isolation. Ten of fourteen concurrent poll reservations succeeded. Two spawned processes then requested 30 ordinary permits and acquired 20 in total. The next reservation was deferred.
- **Response lost after commit.** The simulator changed the shipment, appended the scheduling event and incremented the effect counter before raising a read timeout. Competing executors converged on one verified operation with one POST and one effect. Simulated process loss after commit also recovered from the expired claim with one effect. A timeout before commit produced one POST, zero effects and manual review.
- **Retries and conflicts.** A connection timeout and a 429 each produced two attempts with identical keys and payloads, and one effect. A 5xx after a simulated effect was reconciled by reading. Generic success without evidence and mismatched slots went to review. The database rejected a payload edit.
- [Boundary tests](../backend/tests/integration/test_transport_boundaries.py) cover binding, stale claims, expired consent, changed contact, conflicting booking, cross-shipment suppression, cancellation and private data handling. [Rule tests](../backend/tests/unit/test_transport_rules.py) cover IST date boundaries, Sundays, PIN format and cooldown parsing. The hosted runs preceded final identity and conflict checks. Those additional checks were exercised locally.

## Reproduction

From the repository root follow [the foundation setup](../README.md#disposable-integration-tests). Use a unique, disposable PostgreSQL database ending in _test with RELAY_ENV=test and an explicit DATABASE_URL. Never point the tests at a shared tenant. Run:

```sh
uv sync --locked
uv run alembic -c backend/alembic.ini upgrade head
uv run alembic -c backend/alembic.ini check
uv run alembic -c backend/alembic.ini current
uv run pytest -q
uv run ruff check backend
uv run ruff format --check backend
uv run mypy
npm --prefix frontend run check
uv run pre-commit run --all-files
git diff --cached --check
```

For optional live use, supply the sandbox key through a worker-only secret store. Create an active local Tenant with a fresh UUID and kind test or eval in the migrated database. Set TMS_TENANT_ID to that local UUID, TMS_API_KEY to the disposable key, TMS_VAULT_HEX to a stable random 32-byte secret encoded as 64 hex characters and TMS_WORKER_ENABLED=true. Use the [native worker launcher](../README.md#native-development). The worker polls open pages, checks closed pages incrementally and recovers only existing authorized operations. The default Compose worker is deliberately offline from the TMS. Never share credential material in a command transcript or Vite environment.

For a supervised validation, keep automatic polling off. Provision a synthetic NDR with the documented sandbox helper, acquire a permit before each authenticated fixture request and record its result. Use TMS.lookup to obtain the exact NDR and Intake.store inside a transaction. Use the same tenant and Vault in Ledger.submit with a new internal authorization ID, explicit confirmation, short expiry, eligible IST date and valid slot. Call execute with the operation ID. Compare a fresh TMS.shipment read with the preflight timeline. For provider replay checks use only the original bytes and key on that disposable fixture. Never create a second booking to diagnose a timeout. Keep the tests and hosted checks separate.

## External limits

A matching read proves observed state, not exclusive attribution. Hosted key retention, payload mismatch handling, concurrent writers, conditional updates, visibility lag, full page consistency, global suppression and payment-mode event names are not established. A local lease cannot undo a request already sent. The application makes no exactly-once remote execution claim. No live customer conversations, evaluator endpoints, public dashboards, real contact authorization or production rollout are included.
