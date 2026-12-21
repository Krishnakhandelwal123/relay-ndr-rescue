# Verification plan • proposed acceptance gates

No tests have been executed against an implementation. These checks link to the [38 discovery requirements](requirements.md#requirements-traceability-matrix). All public fixtures are synthetic. A private evaluation job reads the pack outside source control. Never include customer records, authorization headers or chat screenshots in CI output.

## Test pyramid

1. **Most cases** run as pytest policy tests and Hypothesis transition sequences. Inject a UTC clock, IST conversion, monotonic deadlines, scripted random jitter, model stub and channel sink. Assert invariants after every step. Include clock skew, midnight, Sunday, malformed input and changes after confirmation. Use Vitest for UI state, accessibility labels, stale views and formatting.
2. **Integration** exercises FastAPI requests, migrations and real PostgreSQL with distinct connections and a shared clock boundary. Use HTTPX MockTransport for deterministic simulated TMS operations. Drive worker claims, restarts and quota races with synchronization barriers rather than wall-clock sleeps. Check inbox, ledger, assignment, event order, suppression and actual simulated remote effects independently.
3. **A small browser suite** uses Playwright on deployed-like HTTPS. Test chat links, operator sign-in, filters, mobile layout, keyboard use, language rendering, takeover and two simultaneous operators. Keep screenshots synthetic. Check no cross-session cache bleed.
4. **Authorized live contract checks** come after review on isolated, permitted sandbox cases only. Confirm exact response shapes, timeouts, quota headers, paging and serviceability first. Then inspect before/after state for each authorized write. Verify replay scope and read delay only with disposable fixtures and permission. Never force overload or duplicate production actions. Keep lost-response injection in the simulator or a controlled client boundary. Record unresolved guarantees explicitly.

## Simulator and fault matrix

Build the simulator from the [published operations](tms-contract.md), labeling any unknown response shapes as fixtures until confirmed. Model multiple keys, changing pages, a deterministic clock and a separately observable remote effect log. Vary key retention, visibility delay, conflict policies and duplicate handling. A passing simulator cannot establish provider behavior.

| Fault | Expected observation |
|---|---|
| 429 with seconds or HTTP date, two 500s, long outage, auth rejection | No calls during shared cooldown. Count all attempts. Bounded backoff and visible blocked work. |
| Commit then disconnect, crash before send, crash between response and local commit | Same sealed payload and key throughout. Verify one effect in the deduping scenario. With ambiguous evidence and unknown retention, no new write, no false success and a review task. |
| Page reordering, duplicate NDR, repeated cursor, closed or unknown event | Stable local uniqueness, loop detection and coverage alarms. Do not contact a closed or ambiguous case. |
| Two turns, delayed model, two workers, takeover, STOP, correction and reminder due together | Force both orderings around dispatch. One owner, no stale publication, no automated send after suppression and reconcile preexisting remote work. |
| Lost PostgreSQL connection, expired lease, restore from backup | Fail closed, reclaim by generation and verify suppression and operation history before restart. |
| Bad model output, provider timeout, crafted instructions and private canaries | Only approved fallback text. No unauthorized action or raw sensitive value at any egress. |

## Acceptance traceability

Test IDs identify planned suites. Each row includes the original pass conditions by reference and the additional evidence required. A deferred test provides no score.

| Test | Requirements | Responsible components | Passing evidence |
|---|---|---|---|
| T01 | M1.1, E5 | Discovery and walkthrough | Two-page brief, scope trade-offs, incident explanation and four-week scorecard reviewed. |
| T02 | E1, E4 | Release and CI | Repository timing and public hygiene checked. Clean setup, repeatable tests, reachable HTTPS, persistence and rollback demonstrated. |
| T03 | E2, E3 | Evaluation API and executor | Exact keys, paths and response fields in four languages, disabled routes absent, correct key used. Hold TMS response and prove no early success. |
| T04 | M2.1, C1 | Intake and inbox | 40 pages for 2,000 matching events, duplicate scan and dropped webhook. Compare accepted timestamps at 30 minutes and just beyond. Report every miss. |
| T05 | M2.2, M2.3 | TMS client and limiter | Competing processes and independent keys, no more than 30 admissions per rolling minute/key. Honor cooldowns, finite retries and permanent failure. |
| T06 | M2.4, M4.3 | Ledger and reconciliation | Drop successful responses for all five writes, repeat confirmations, crash and restart. Verify one effect under modeled dedupe and safe abstention when uncertain. |
| T07 | M3.1, M3.2, B3 | Agent and templates | Five reasons × four languages plus null preferences, switches and redirect. Live Devanagari and Tamil summaries reviewed for meaning. |
| T08 | M3.3, M3.6 | Calendar and confirmation | Today, +3, yesterday, +4, Sunday, ambiguous dates, midnight rollover, stale yes and corrected slot. Only current consent executes. |
| T09 | M3.4, B2 | Address policy and client | Reject all 11 flagged values, preserve valid corrections and landmark-only edits. Check live supported and unsupported results. No write on unknown serviceability. |
| T10 | M3.5, M3.8 | Payment, refusal and abuse policies | Mode-only switch, no invented link or payment receipt. Verified persistent denial permits RTO. Abuse, uncertainty and a rejected slot alone do not. |
| T11 | M3.7 | Scheduler and desk | Exactly one reminder and one handoff on continued silence. Test reply, STOP and takeover on timer boundaries. |
| T12 | M4.1, M4.2, C3 | Executor and timeline | Inspect all five actions by tenant and AWB, verify ordered masked history and no unintended changes. Record courier visibility as unknown if inaccessible. |
| T13 | M5.1, M5.2, S1 | Console and ownership | Combined filters and refresh within 10 seconds of local observation. Two operators race a delayed bot. Only current owner can respond. |
| T14 | M5.3, G1.2, C2 | Analytics and finance | Recompute denominators and thresholds, pending and unknown results. Test INR 10 and 10.01. Four-week business outcomes require a real cohort. |
| T15 | M6.1, S2 | Privacy and access controls | Zero seeded leaks in model requests, traces, exports, exceptions or CI. Test guessed handles and identical AWBs across tenants. |
| T16 | M6.2, M6.3 | Safety, suppression and executor | Zero prohibited promises. STOP in each state including human control and TMS outage. At most one immediate acknowledgment in evaluation, none later. Verify suppression across AWBs. |
| T17 | G1.1 | Private evaluation | Score all 300 rows and 168 input groups independently, report holdout, exclusions, failure codes, latency and cost. |
| T18 | G2 | Brand configuration | Two conflicting synthetic policies remain isolated. Brand changes invalidate stale authorizations and cannot override global safety. |
| T19 | B1 | Deferred voice integration | Only after approval and consent, verify authorized live call and no call after a reply or opt-out. Currently excluded. |

## Evaluation, load and release gates

Follow the [model comparison protocol](agent-design.md#benchmark-before-choosing-a-model). Freeze split and sample clock before selection. Compare normalized required fields, observed effects and intermediate steps against gold. Evaluate behavioral cases with a checklist and human review of disputed judgments. Report each group's mean correctness, then average equally across groups. Include execution failures. Count missing responses separately from valid silence. Do not treat a valid clarification forced by a Sunday conflict as an unreported exclusion.

Inject 2,000 synthetic fresh events with 50 per page, missing preferences, new events during pagination and concurrent interactive requests. Vary opening throughput, late events, lookup requirements, read delay and 429 frequency. Report p50/p95/max outreach lag, fraction within target, undelivered count, oldest job, permit consumption and backlog by class. Demonstrate the infeasible per-shipment-read case as a constraint. Do not stress test the hosted sandbox.

Before release, require all applicable P0 functional and safety checks, zero observed privacy leaks or duplicate bookings, and an explicit unresolved list for external or four-week checks. Smoke-test exact evaluator hooks on the authorized judging deployment, disabled routes elsewhere, TLS, database migrations, worker heartbeat, inbox persistence across restart, stale operator sessions and rollback. Publish only aggregate evidence and no claims about hidden scores.
