# Release candidate validation · 24 December 2026

## What ran

Baseline main was clean at `5585a4139893192d1b5f925afb6eea59ab17b0bb` with five commits. The first was authored on 21 December at 22:18 IST. The [official rules](https://testingauth.acciojob.com/aiopen/rules.html) specify 21 December for the brief unlock. The exact time is unspecified. Preserve all original dates. GitHub CLI returned the authorized personal account. The [public repository](https://github.com/Krishnakhandelwal123/relay-ndr-rescue) was created on 24 December 2026 at 13:31:11 UTC (19:01:11 IST). Anonymous API reads confirmed public visibility and main at the reviewed six-commit revision. No commit timestamps were rewritten.

| Scope | Evidence and boundary |
|---|---|
| Baseline | 112 backend tests with disposable PostgreSQL, frontend lint, formatting, 6 tests, TypeScript and Vite build passed. |
| Candidate | Ruff lint and formatting, mypy, Alembic upgrade and schema check, 115 pytest cases passed. One Starlette test client deprecation warning. npm audit and pip-audit of the exported lock returned no known vulnerabilities. No claim about base-image CVEs. |
| Packaging | Both images built on Docker Desktop. Release configuration used fresh disposable credentials, localhost only, Caddy local CA, Nginx, production API and worker, PostgreSQL 18.7, level 0005. Observed TLS 1.3 database sessions. |
| Edge and desk | Frontend root, health and readiness returned 200 over TLS. Operator login and secure scoped cookie, origin rejection, queue, metrics, brand edit, review list, one-use invitation, missing scope rejection, history, chat message, takeover, resume, logout, 413 and 429 passed. A test first omitted the chat scope and then expected the wrong owner value. The corrected client passed with the documented scope and human owner. Browser responsiveness and native rendering evidence comes from the [earlier local browser run](final-testing-report.md). |
| Real sandbox | Both POST routes returned the required shapes through localhost HTTPS with two fresh tenants. Invalid key and unknown AWB were rejected. Corrected morning to evening, stopped and restarted DB, API and worker before confirmation, then confirmed twice. Independent reads counted one scheduling event for the first shipment, evening slot, zero for the second. A separate same-key replay also had one effect. Both Hindi and Tamil openings contained native script. |
| Serviceability | Relay's TMS client with a separate disposable desk key returned true for 110011 and false for 000000. A prior probe of 110001 was negative. These are sandbox observations only. The helper's broad initial read was stopped and the desk test limited to three chat openings. No real customer outreach. |
| Recovery | After service recreation and worker restart the ledger had one verified operation, one attempt. A worker running directly as PID 1 delayed shutdown. Enabling init reduced the measured restart command to 3.27 seconds. An immediate heartbeat check during startup failed. Subsequent worker probe passed. Restored a custom-format dump into a separate scratch database. Found revision 0005, seven chats and one verified single-attempt operation. |
| Safety | No known test secrets or credential header patterns in captured release service logs. A prior clock-jump replay had seven errors. New tests inject ±1 hour, including matching host/DB jumps and independent DB skew. Pause tests hold a new write and recover a previously dispatched simulated effect once. No live fault injection. |

The production guard compares elapsed monotonic time with UTC and checks DB time on transactions and readiness. Skew above two seconds blocks new work. Transaction completion rechecks the local offset. Persisted UTC timers, generation-fenced leases, original inbound timestamps, IST date bounds and final expiry validation remain in force. This cannot detect a common wrong clock at process startup. Authenticated NTP and external monitoring remain deployment prerequisites. The prior cancellation failures were correlated with clock changes. Their exact cause was not proven.

## GitHub and release evidence

[GitHub Actions run 51595345369](https://github.com/Krishnakhandelwal123/relay-ndr-rescue/actions/runs/51595345369) passed all three jobs on `6a6aeec60a99bca5173bb79f0453dcb9c705b28e`. Backend included PostgreSQL and Alembic checks, pytest and dependency scanning. Frontend included build, types, tests and npm audit. Release scanned history and started the release containers with verified local TLS on the hosted Linux runner. The deployment workflow was not dispatched. Check the [Actions page](https://github.com/Krishnakhandelwal123/relay-ndr-rescue/actions/workflows/ci.yml) for follow-up documentation revisions.

The workstation rehearsal observed HTTP 308, HTTPS 200 and all six configured security headers on the root, desk, chat, liveness and readiness routes. There were zero outstanding or manual-review operations before cleanup. Docker registry manifests advertised linux/arm64 for the five base images. The OCI environment, actual ARM64 builds, public certificates and external end-to-end access remain unverified.

## Publication controls

The offline review covered 228 file versions across the original history and staged candidate. Gitleaks reported no findings across six commits. One generic opt-out phrase also appears in parser vocabulary. No client records belong in the repository. The only intended binaries are licensed fonts and three reviewed synthetic PNGs with image-only chunks. The original commit identity remains part of Git history. Python and npm metadata include MIT, BSD, Apache, MPL, LGPL psycopg, CC BY and other notices. Font licenses ship beside the assets. Preserve upstream notices and review redistribution terms before distributing binary bundles. No project-wide license grant is assumed.

## Public acceptance checklist

No public host has been provisioned. Repeat these checks on the externally verified origin. Save only aggregate outcomes and commit IDs.

- [ ] Check the public repository creation timestamp and ancestry, anonymous access, passing Actions jobs on the release SHA, deployment approval and host build architecture.
- [ ] Verify DNS from a separate network, HTTP redirect, trusted TLS chain, headers, served assets, readiness, worker heartbeat and DB TLS. Check reboot persistence.
- [ ] Use private operator credentials. Check queue, conversation history, takeover, resume, protected brand settings and reconciliation. Redeem one scoped invitation once, test native Hindi and Tamil, inspect desktop and narrow mobile widths and test STOP.
- [ ] Run the opt-in smoke below against the approved sandbox deployment only. Validate a single corrected booking, negative requests, two independent keys, serviceability and post-restart state. No production accounts or uncontrolled load. Review response times against the 110-second evaluator budget.
- [ ] Check redaction and backup restore, demonstrate the dispatch gate, review unresolved operations and verify the worker after restart. Record the public URL only after external success.

```sh
export PYTHONPATH=backend
export RELAY_SMOKE_ORIGIN="https://$HOST"
uv run --locked python evaluation/sandbox_check.py --create-disposable-fixtures --https
```

This creates disposable official fixtures and performs sandbox writes. Verify the trusted target first. For a coordinated restart set RELAY_SMOKE_CHECKPOINT to a new private file path before running. When that file appears, restart services, verify readiness and rename the flag within 300 seconds. The harness holds secrets in memory only. Never bypass certificate verification. RELAY_SMOKE_CA is for a private rehearsal CA only. The local tests do not measure live LLM usage, voice calls, public latency or real delivery outcomes.
