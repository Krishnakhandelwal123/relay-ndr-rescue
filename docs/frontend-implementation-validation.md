# Relay web pilot • implementation and validation

This milestone connects the browser to the existing FastAPI agent, PostgreSQL state and TMS operation ledger. All local journey evidence uses invented records and a simulated transport. No hosted model run, public deployment or customer contact was performed.

## Screens and data flow

| Screen | Behavior |
|---|---|
| Sign-in and shell | Operator profile, mobile navigation, breadcrumbs, light, dark and system modes, session expiry and logout. Health details show recent permit use, last success and open-feed scan. |
| Overview | Filter by IST attempt dates, brand, reason and language. Review the daily series, five reason counts, definitions and actionable queues. |
| Shipments | Exact AWB search via request body, masked result references, 15 rows per page, age, attempted time, language, reason, escalation, ownership, outcome and operation filters. |
| Conversations | Queue, transcript and shipment context with proposal revision, consent, execution evidence and timeline. On narrow screens select a thread and open context on demand. Operators claim, send approved templates, release to the desk or explicitly resume AI where permitted. |
| Reconciliation | Review individual pending, uncertain, rejected, manual and verified operations. Check TMS evidence reads the shipment and compares it to the stored baseline. Inconclusive cases stay on hold for investigation. The control cannot dispatch or change ledger state. |
| Customer chat | Brand-specific opening, language choice, native text and script fonts, short replies, slot selection, address and PIN correction, prepaid and return requests, confirmation, help and STOP. The TMS owns payment links. |
| Brand settings | Leads save tone, languages, permitted actions and reminder/escalation delays (1–1,440 minutes each). Revision checks reject lost updates. Existing chats keep their rules snapshot. Safety checks stay global. |
| Evaluation | Leads see the bundled [aggregate](../backend/relay/api/fallback.json) from the [approved deterministic replay](agent-implementation-validation.md), with mode, source, language, outcome, fields, safety and duplicate counts. The earlier 299/300 result used simulated transport and 168 distinct input groups. It is separate from operational data and provides no live-model estimate. |

React Router separates customer and staff routes. TypeScript adapters send same-origin requests. TanStack Query scopes case detail by selection, cancels obsolete reads and refreshes on reconnect. Normal foreground intervals are two seconds for chat, five for cases, ten for session health and thirty for metrics. Staff controls reset when the case changes. Tailwind and local shadcn components share theme tokens with Recharts and Lucide. Inter, Noto Sans Devanagari and Noto Sans Tamil are served locally with their licenses.

## Browser API

All paths below are relative to `/api`. The browser receives public projections and opaque local identifiers. Exact lookup values stay out of routes. Mutating commands carry checks for the applicable revision or ownership. No browser client accepts a TMS key.

| Method and path | Scope and effect |
|---|---|
| POST `ops/login`, GET `ops/session`, POST `ops/logout` | Authenticate, fetch profile and local integration health, revoke cookie session. |
| POST `ops/overview`, POST `ops/cases` | Filtered local reads within the operator's brand scope. |
| GET and POST `ops/cases/{nid}` | Retrieve sanitized detail or request `open`, `invite` (lead), `take`, `reply`, `release`, `resume`. |
| POST `ops/operations/{oid}/verify` | Scoped remote read with shared rate budget. No retry of a shipment write. |
| GET `ops/brands`, POST `ops/brands/{bid}`, GET `ops/report` | Scoped policies, lead-only edits and lead-only aggregate report. |
| POST `chat/exchange`, GET `chat/thread`, POST `chat/messages` | Consume a single-use ticket, read one conversation, submit a turn through Agent.receive. |

The separate, flag-gated evaluator remains at POST `/api/eval/conversations` and POST `/api/eval/conversations/{id}/messages`. Its payloads, response shapes and wait-for-write behavior remain independent of browser authentication. Use FastAPI directly for evaluator traffic.

## Access, ownership and durability

Migration `0005` adds `desk_operator`, `web_access`, `brand_policy` and `chat_receipt`. A configured active test tenant bounds pilot access. Staff queries enforce brand restrictions on the server. Unrecognized or expired sessions return 401, prohibited lead actions 403 and stale commands 409. Out-of-scope cases are hidden. Staff views mask shipment references and withhold unrestricted free text and sensitive address details. The customer sees their own thread.

Provisioned passphrases use a random salt and PBKDF2-HMAC-SHA256 with 600,000 iterations. Five failed attempts block the account for five minutes. The server stores token digests. Separate HttpOnly, SameSite Strict cookies expire after eight hours for staff and 30 minutes for customers. HTTPS enables Secure cookies and is required in production. POST requests require the configured Origin and a custom browser header. See OWASP guidance on [password storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [sessions](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) and [CSRF](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).

A lead issues a 30-minute bearer invitation. Opening the link clears its fragment and exchanges the secret once. A tab holds only a non-secret session identifier in session storage. A mismatched tab cannot read or post using a replacement cookie. Treat unredeemed links as sensitive. Use separate browser profiles for simultaneous chats.

The polling worker can create openings for eligible ingested events when explicitly enabled. The manual open command uses the same locked service. Concurrent opens converge on one chat and one opening. Reminder and no-response escalation use persisted worker state. No transport receipt is inferred. Turn tokens deduplicate resubmission and version, ownership epoch and proposal checks reject stale confirmations. STOP takes precedence over stale state and suppresses further outreach. A takeover invalidates unsafe pending consent. All shipment changes continue through the original policy and durable ledger.

## Measurement rules

- The cohort follows the selected failure dates in IST and authorized filters. Events count NDR rows. Shipments count distinct shipment IDs. Daily and reason charts count events.
- Contacted counts distinct customers with a recorded opening. The separate shipment denominator counts distinct shipments with openings. Response rate divides those shipments with any recorded customer turn by that denominator. An opening is an outreach proxy only.
- Resolved counts chats in resolved state. Verified actions count verified address changes, re-attempts and prepaid requests. An RTO decision can resolve a case without rescuing it.
- Median and p90 use linearly interpolated durations from the earliest selected attempt to the first verified non-opt-out decision per shipment. The sample count excludes unresolved shipments.
- Escalations count unsuppressed desk-owned chats. Overdue outreach counts unsuppressed open events older than 30 minutes without a chat. Uncertain writes count incomplete effects needing investigation. Health derives from local TMS budget, errors, throttling and recent success within ten minutes.
- Delivered shipments, rescue percentage, terminal RTO rate, re-attempt success and rupees per rescue show **Not available** until delivery, attempt and spend evidence exists. Use [discovery definitions](requirements.md) for rollout. A verified booking proves a change only. No synthetic cost or achievement of pilot targets is inferred.

## Local demonstration

Follow the [native setup](../README.md) for Python 3.12, uv, Node 24 and locked packages. Use an empty, disposable PostgreSQL database whose name ends in `_test`. Set DATABASE_URL privately to its psycopg URL. Do not reuse the pytest database while running the demo. From the repository root in PowerShell 7 run the following.

```powershell
$env:RELAY_ENV = 'test'
$env:WEB_ORIGIN = 'http://127.0.0.1:5173'
$env:PYTHONPATH = "$PWD\backend;$PWD\backend\tests"
$env:PILOT_PASS = Read-Host 'Temporary synthetic passphrase' -MaskInput
uv run --locked alembic -c backend/alembic.ini upgrade head
uv run --locked python -m integration.web_demo
```

In a second shell run `npm --prefix frontend run dev`. Visit [the desk](http://127.0.0.1:5173/ops) and use the temporary passphrase for `lead` or `desk`. This test-only entrypoint seeds 112 synthetic NDRs, 38 initial conversations and a simulated TMS. As lead, search for DEMO8000, create a customer link, choose a valid date and slot and confirm. Inspect the operation and timeline. DEMO8009 starts in manual review. Use a fresh database per run.

For automated reproduction use installed Chrome and install Playwright only into the ignored tools directory with `npm install --prefix .local/webtools --no-save --no-package-lock playwright@1.66.1`. From a third terminal set the same temporary PILOT_PASS privately, set `$env:NODE_PATH="$PWD\.local\webtools\node_modules"` and run `node evaluation/browser.cjs` against fresh fixtures. Local captures go to ignored `.local/`. Stop servers with Ctrl+C and discard the isolated test database after the run.

For an authorized native sandbox use separate stable TMS_TENANT_ID, TMS_API_KEY and TMS_VAULT_HEX values for the API and worker. Set WEB_ORIGIN to the exact browser origin. Run `uv run python -m relay.provision operator "Pilot operator" --lead` with backend on PYTHONPATH. Omit `--lead` for desk staff and repeat `--brand` for exact brand restrictions. Omitting brand restrictions grants all brands in that tenant. Only enable TMS_WORKER_ENABLED and WEB_OPENINGS when approved for that sandbox. Compose defaults leave remote polling off.

## Validation and limits

- Ruff lint, formatting and mypy passed. Pytest passed 98 tests including the previous 97, the evaluator regressions and the new authenticated API integration journey. One Starlette TestClient deprecation warning remains.
- A fresh PostgreSQL database upgraded to 0005, downgraded to 0004 and returned to 0005. Alembic detected no drift on either head check. Use disposable data for rollback because the downgrade drops web tables.
- The frontend check passed ESLint, Prettier, six Vitest cases across two files, TypeScript and the production Vite build. A worker startup timeout during concurrent builds cleared on rerun. Extracting shared filters separated the 373 kB entry and 441 kB on-demand dashboard chunks.
- The API journey exercised unauthorized reads, invalid origin, brand and lead restrictions, competing claims, expiry, logout, a mismatched customer tab, one-time tickets, duplicate turns, stale confirmations, concurrent opening and STOP. The existing evaluator test checked both exact response shapes, per-key isolation, a restart, lost write response, a single effect, repeated confirmation and opt-out. Both routes were also tested disabled.
- Docker Compose configuration and builds passed. The migration job exited 0. PostgreSQL, API, worker and frontend were healthy on isolated loopback ports. Nginx returned 200 for the landing page and readiness, 401 for an anonymous staff session and 404 for a browser request to the evaluator. The isolated Compose project was removed after testing.
- Local checks follow the repository CI jobs. Hosted GitHub Actions did not run here.

### Browser evidence

Playwright drove headless Chrome against Vite, FastAPI and PostgreSQL with the real agent and ledger, deterministic interpretation and HTTPX transport fixtures. The journey covered keyboard sign-in, dashboard rendering, filter and pagination changes, exact lookup, a failed read and retry, switching threads, language selection, English booking, Hinglish correction, Hindi and Tamil confirmation, invalid PIN and correction, prepaid and return confirmation, human claim and template reply, return to AI, STOP, reminder visibility, manual review and evidence lookup, policy editing, evaluation and logout.

| Viewport | Captures and inspection |
|---|---|
| 1440 × 900 | Sign-in, overview in both themes and shipments. Checked chart axes, labels and spacing. Improved dark ticks and differentiated reset controls. |
| 1280 × 800 | Three-column workspace, review dialog, settings and evaluation. Checked selected shipment, message and timestamp readability, evidence and confirmation states. |
| 768 × 1024 | Queue rows and collapsible navigation. Added field labels to stacked rows. Tested Escape to close navigation. |
| 390 × 844 | English and Tamil customer confirmation with native-script bubbles and accessible action controls. |

Each capture waits for web fonts and checks the document for horizontal overflow. Screenshots are local synthetic artifacts excluded from Git. The runs validate behavior at these viewport sizes. They do not certify full WCAG compliance or coverage across browser engines.

This is a single configured pilot tenant per server. No external distribution of links, production identity provider, delivery receipts, live expenditure feed, real carrier side effects or physical-device validation was exercised. Review session cleanup, access lifecycle, load and native-language copy before field rollout.
