# Five-day delivery plan and milestone status

Discovery, architecture, design, foundation, transport and multilingual agent milestones were approved before this frontend milestone. The [implementation record](frontend-implementation-validation.md) supersedes the estimates below for delivered scope. The desk, chat, reconciliation, lead policy editor and aggregate evaluation view use authenticated APIs and migration 0005.

The next gate is final evaluation in a separate approved sandbox. Repeat the hidden-contract journey, check real latency and quota pressure, verify ambiguous-write evidence and review native copy with speakers. Before field use, agree on link distribution, contact receipts, retention, terminal delivery events and the cost feed. Public deployment and external messaging remain out of scope.

## Original estimates and delivery order

Estimate **40 engineering hours** for a narrow demonstration by one experienced full-stack engineer. This assumes access to a suitable host, identity provider, approved model, deployment secrets, reviewer availability and isolated sandbox data on day one. It is an aggressive estimate with limited contingency. Unavailable credentials, unexpected API behavior or slow provider approvals can move the schedule. A production rollout and four-week outcome measurement are separate.

| Day | Proposed effort | Exit evidence |
|---|---|---|
| 1 • Contract first | 2 h verify access, unlock timestamp, registry locks and sandbox reads. 3 h release pipeline, HTTPS, identity and database migrations. 3 h synthetic chat, exact evaluator start and durable inbox. | One authenticated, tenant-scoped opening through a deployed vertical slice. Confirm whether safe feed-only opening is possible. |
| 2 • Remote safety | 2 h polling, paging and quota. 3 h proposal, ledger and verified re-attempt. 3 h fault injection, recovery, STOP and takeover fences. | Lost-response and restart demo, durable suppression, competing requests under shared quota. No general writes before the safety gate. |
| 3 • Customer outcomes | 3 h local masking, model adapter, four-language state machine and confirmation. 3 h address, prepaid, refusal, abuse and serviceability. 2 h calendar, safety and language regression tests. | All five reasons, nine dispositions, both evaluator hooks and no raw customer context at model boundary. |
| 4 • Operations | 3 h filtered queue, timeline, ownership and replies. 2 h reminder, escalation and recovery views. 2 h metrics and INR explanation. 1 h native-script and private scoring preparation if P0 permits. | Operator takeover under load, one reminder then handoff, cohort calculations and visible unresolved work. |
| 5 • Freeze and verify | 3 h integration, privacy, concurrency and authorized contract checks. 2 h deployment smoke and rollback rehearsal. 2 h README, evidence and incident walkthrough. 1 h contingency. | Reproducible public instructions, reachable HTTPS, flag isolation, fault evidence and a transparent limitations list. |

**Scope rule.** Protect all mandatory tests, client-required pincode checks and cost transparency. Prefer native-script demonstrations and a private all-300 evaluation if time remains. Budget an additional 4–8 hours for a complete multi-model benchmark and fluent review if not available within the five days. Brand-specific overrides follow P0 work. Defer voice. Drop optional charts and decorative UI before cutting tests. If a mandatory gate fails, state the gap and limit the demo rather than waive safety.

## Frontend delivery order and revised effort

The original 40-hour plan includes approximately 8 hours of minimal UI work. The more complete P0 specification below replaces that allowance. Estimates are engineering time, not elapsed time or a guarantee. The five-day target is most credible with frontend and backend work overlapping after the contracts are agreed.

| Day | Frontend priority and integration gate | P0 hours |
|---|---|---:|
| 1 | Agree ordinary web projections, session scope and proposal binding. Establish tokens, themes, shared controls, sign-in and route boundaries. Verify the exact evaluator endpoints remain independent of the frontend. | 3–4 |
| 2 | Build the customer chat, languages, free text, slot and address review, STOP and uncertainty. Bind consent to the latest valid proposal. Verify the server persists the operation before dispatch. | 5–6 |
| 3 | Deliver searchable queue, filters, workspace, ownership, approved messages and stale-selection guards. Use local projections and reserve TMS capacity for interactive conversations and confirmed writes. | 5–6 |
| 4 | Integrate overview, cost details, health, review drawer and outage states. Separate verified actions from actual deliveries. Keep analytics tabular first. | 4–5 |
| 5 | Run [UX acceptance](ux-acceptance-criteria.md) on responsive layouts, accessibility, reconnects, concurrent operators, privacy and evaluator isolation. Fix P0 regressions. | 3–5 |

**Revised P0 estimate** — 20–26 frontend hours plus roughly 32 remaining full-stack hours gives 52–58 engineering hours. With one engineer and a strict 40-hour ceiling, use shared queue and workspace layouts, embedded health and review panels, standard controls and tables. Re-estimate after the first integration slice. The complete P0 design cannot confidently be promised in 40 hours. Protect safety, truthful metrics, four-language chat and evaluator compatibility.

**Optional work** — Allow 3–5 frontend hours for P1 chart polish, native-script review refinements and the aggregate evaluation view, plus 2–4 hours for a P2 brand policy preview. The original benchmark allowance is separate. Defer full brand editing, voice and dedicated monitoring pages. Do not add navigation to screens without backing evidence.

## Proposed release design

- Choose a managed always-on HTTPS web service, private worker and backed-up managed PostgreSQL in one approved region. Serve built static assets from the same origin. Use separate evaluation and normal deployment scopes, immutable image digests and isolated credentials. Local Compose runs API, worker, database and simulator. No persistent state in a replaceable container.
- Verify host quota, idle behavior, inbound request timeout, region, database connections, backup recovery and log redaction before choosing a plan. Budget fixed web, worker and storage costs plus model usage. Avoid a nominally free sleeping tier that would break polling. No provider price is assumed.
- GitHub Actions on review runs type checks, clean builds, Python and browser tests, migration checks, secret scanning and container vulnerability checks against synthetic fixtures. Restrict permissions, pin actions, block untrusted pull requests from secrets and gate deployment on approval. Keep private evaluation separate. Record commit, schema revision and image digest.
- Deploy additive, backward-compatible migrations once. Verify readiness, bring up the new API, switch traffic and drain the old worker before enabling new claims. Use generation fencing when old work overlaps. Confirm the intended flag, health, operator authorization and synthetic flow. Enable polling and mutations separately after their gates.
- Keep TMS credentials and encryption material in the platform secret store. Use managed TLS and a private database connection. Liveness checks process health. Readiness verifies database connectivity, compatible schema and required configuration. Monitor worker heartbeat separately. A TMS outage must remain visible without triggering a container restart loop.
- Use structured, sanitized logs and OpenTelemetry spans for permit wait, poll age, backlog, worker lease expiry, model latency, time to first chat, verification delay, uncertain actions and manual handoff age. Alert immediately on leakage, unauthorized actions, duplicate bookings or contact after suppression. Proposed warning at 20 minutes of uncontacted age, breach after 30. Use no identifiers in metric labels.
- For rollback pause new dispatches, preserve STOP intake and local suppression, drain requests and inventory uncertain operations. Restore the previous compatible image, verify health and migrations and reconcile in-flight actions before resuming. Avoid destructive down-migrations. For database loss restore to a separate instance and reconcile external effects, lost opt-outs and quota state before any contact. Never replay the entire ledger.

## Review summary and remaining decisions

The image's major responsibilities fit the monolith. The significant additions are a shared per-key budget, persistent confirmation and dispatch evidence, an ownership fence and explicit privacy boundaries. The model does not own dispatch. The [capacity analysis](architecture.md) shows why a shipment detail request per opening is infeasible for a 2,000-event burst.

| Decision or unknown | Evidence needed before proceeding |
|---|---|
| Product design approval | Review the [wireframes](ui-design.md), identity checks, priority ordering, exact AWB lookup, revised effort and web projections. Keep the [agent authority model](agent-design.md) and confirm real-world STOP acknowledgment policy. |
| Sandbox behavior | Verify feed completeness, mutable pages, idempotency retention, replay status, read consistency, concurrent updates and courier visibility. Keep ambiguous writes under review. |
| Judging interface | Confirm hard timeout, duplicate starts, error expectations, evaluator lifespan and permission for controlled sandbox tests. |
| Customer contact and privacy | Clarify quiet hours, contact identity, fallback language, timer intervals, cross-shipment opt-out, retention, data processing and operator permissions. |
| Hosting and cost | Verify approved host and model access, log controls, region, latency, currency conversion, unit costs and acceptable spend. |
| Business proof | Confirm the 31% denominator, terminal delivery evidence, re-attempt cohort, resolution clock and attribution. Distinguish chat acceptance, reply, confirmed action and delivered rescue. |

For the walkthrough, show a correct booking, a lost response reconciled without a second booking, a pincode rejection, human takeover and STOP. Explain a wrong reschedule by comparing consent, actual TMS effects and operator actions. Pause further changes, involve dispatch, confirm the correction and report affected scope. Review week-one outreach, failures, verified rescues, opt-outs and cost daily. The four-week targets remain prospective.
