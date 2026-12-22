# Final testing record

Baseline c6de6a1b1b58892fb87493363b01b3301805be85 on Windows with Docker PostgreSQL, the repository Python environment and locked frontend dependencies. The review used distinct disposable databases for replay, integration tests, load and synthetic browser fixtures. This was an existing checkout. No private pack files were copied into the tree. No public deployment or hosted CI run was attempted.

## Reproduction

Follow the [root setup](../README.md), [evaluation commands](../evaluation/README.md) and [synthetic browser instructions](frontend-implementation-validation.md#local-demonstration). Use an isolated database ending in _test. Apply head, downgrade to 0004 on a disposable instance, reapply head and run Alembic check. Never downgrade an active pilot database. Run Ruff, mypy, pytest, the frontend check, the browser script, pre-commit and Git whitespace checks. Contract, replay and host limitations are in [evaluation results](evaluation-results.md).

| Check | Observation |
|---|---|
| Locked setup | uv sync --locked --offline resolved 55 packages and checked 54. Windows initially locked a native Lightning CSS module while Vite was running. Stopping the local server allowed npm ci --prefer-offline to install 320 packages in approximately four minutes. Neither lockfile changed. |
| Migrations | Fresh upgrade, downgrade to 0004 and upgrade to 0005 completed. Alembic reported no new upgrade operations. |
| Backend before changes | 98 passed in 138.91 s, one Starlette TestClient HTTPX deprecation warning. |
| Backend after changes | 112 passed in 400.65 s, same warning. No skipped tests were counted. Ruff checks and mypy passed. |
| Frontend | Six tests across two files passed in 42.87 s. ESLint, Prettier, TypeScript and Vite passed. Build 3.70 s, full check 129.45 s. Entry 373.36 kB and separate overview 441.43 kB before compression. |
| Replay | [Aggregate results](evaluation-results.md) include the original miss, independent set, additional transfer set and execution failures. |
| Load | [Measured performance](performance-report.md) includes all 2,000 private events twice. |

The earlier Vitest error originated in the pool startup handshake before tests reached assertions. The locked script already uses a single threads worker at a time. The clean run reported roughly 11.02 s per worker including environment setup, with environment and setup accounting for most of test time. The startup timeout did not recur in that run. Disk and CPU contention remain plausible, unconfirmed contributors. Run this check separately from image builds on constrained machines. No assertions or timeouts were weakened.

## Transport and consent checks

The integration recovery matrix asserts one remote effect for a lost response after commit, a 500 after commit, stale first read then visibility, connection retry, 429 retry and cancellation after commit. A conflicting remote slot yields one **conflicting** effect and manual review. Read timeout before commit, generic success without evidence and rejection each yield zero effects. Concurrent ledger execution and repeat submissions do not duplicate a booking. Retry attempts keep their original key. The new rollback test observes zero writes before transaction commit, then expires a pre-dispatch lease and observes exactly one effect after recovery. These simulated interruptions are narrower than forcibly terminating a host.

The agent integration suite covers three concurrent confirmations, stale address and slot corrections, STOP during takeover and uncertainty, reminder cancellation, persistence and suppression on a new NDR. New cases require zero changes after negated or conditional intent, an ambiguous draft, repeated return requests and unrelated shopping questions. The web suite now checks date and age limits, session rotation and throttling, request origin and custom header, query binding and rejected unauthorized commands.

## Browser and infrastructure

Screenshots are synthetic and excluded from Git. The review covered 1440 × 900 desktop dashboards in both themes, the 1280 × 800 three-column workspace, 768 × 1024 tablet queue and 390 × 844 customer chat. Chart labels, masked references, tablet field labels, Hindi and Tamil glyphs, confirmation buttons and the distinction between a verified schedule and unconfirmed delivery were inspected. No physical devices or other browser engines were tested.

The host experienced a clock jump and a session interruption. A Chrome launch timed out, one test API became unready and a partial browser journey ended with the session. Only complete runs qualify as passes. The browser audit records uncaught page errors and unexpected console errors, ignoring expected unauthenticated and intentionally aborted resource failures. It exercises a representative journey, without exhaustive link or accessibility certification.

The locked Vitest runner applies a 60-second START_TIMEOUT to the worker handshake. The second frontend check completed in 89.00 s with 6/6 tests in 20.07 s, worker startup around 5.18 s and build in 4.25 s. Neither run reproduced the historical startup timeout.

The first complete console-monitored journey failed after 135.10 s. A separate probe confirmed a 404 on /favicon.ico. Relay now supplies a local SVG icon in both Vite and Docker build contexts. Playwright checks the declared icon and its HTTP response. Expected browser errors include anonymous session probes returning 401 and the deliberately aborted queue read.

The final Chrome journey passed in 133.78 s with 11 captures, zero uncaught page errors and no unexpected console errors. It covered keyboard access, dark mode, navigation, filters, retry, language switching, four-language confirmations, invalid PIN correction, approved human reply, handback, STOP, prepaid, RTO, reminder visibility, read-only verification, policy edits, the regression report and logout. The purpose-built fixtures use synthetic records. No hosted messages were sent.

Docker Compose configuration, build and readiness passed on isolated loopback ports in 218.87 s. Migration exited 0. PostgreSQL, API, worker and frontend reported healthy. The frontend returned 200 for the root and readiness, 401 for anonymous session access and 404 for evaluator access via the web proxy. The icon returned image/svg+xml. Hosted CI, public TLS and public route reachability remain untested.

Pre-commit passed all four hooks. The staged diff passed Git whitespace checks and local checks for private identifiers, raw data lines and credential patterns. Both independent sets had zero exact script matches against the private pack. These checks do not establish semantic independence or constitute an exhaustive secret audit.

See the [security review](security-audit.md) and [release scorecard](release-readiness.md) for residual risks, walkthrough and review gates.
