# Relay requirements and acceptance plan

M, G and B retain the competition's mandatory, good-to-have and bonus classifications. E covers submission and evaluator expectations, C adds client outcomes and S denotes proposed safeguards. P0 protects client commitments and base scoring, P1 adds evaluation evidence or native scripts, P2 is conditional and P3 is deferred. Client obligations take precedence over optional rubric placement. Test procedures and operational definitions below are proposals. No acceptance test or four-week result is claimed.

### Evidence key

- **PS** is the supplied competition statement, including its evaluator hooks, checklist and walkthrough.
- **CB** is v1.1 `client_brief.md` (problem, pilot, constraints and four-week targets).
- **KO** is `kickoff_transcript.md`. The TMS engineer covers polling, limits, deduplication and STOP. The desk lead covers language, abuse and address capture. The ops head covers denial, payment, handoff, takeover and finance.
- **D** is the [v1.1 dataset analysis](dataset-analysis.md) of both JSONL files. **R** is the v1.1 README on tenant seeding and customer turns.
- **API** is the [verified published endpoint inventory](tms-contract.md). Unpublished behavior is tracked in the [decision register](assumptions-and-risks.md).

## Evaluation contracts

Verbatim from the brief. The field lists below use its shorthand.

> Test hooks our automated tests use (keep them exactly; enable them with an env flag on your deployment):
> - POST /api/eval/conversations with {"awb", "tms_api_key"} starts the conversation for that shipment's NDR, reading it from the TMS sandbox with that key, and returns {"conversation_id", "messages": [{"text"}]}.
> - POST /api/eval/conversations/{id}/messages with {"text"} delivers one customer message and returns the agent's replies {"messages": [{"text"}]} once it has finished acting on it (including any TMS write-back).

The evaluator plays customers in English, Hinglish, Hindi and Tamil and inspects TMS state. A successful write can lose its response. No error response format, timeout or extra evaluator authentication is specified.

## Requirements traceability matrix

### Client outcomes

| ID | Priority | Requirement and pass condition | Evidence |
|---|---|---|---|
| C1 | P0 | On every eligible NDR, first chat outreach occurs within 30 minutes of attempted_at, including polling delay. Test at 30 minutes and just beyond. List late arrivals and missing sends as breaches. Show suppressed cases separately. | CB, D |
| C2 | P0 | At four weeks compare the same pilot-brand cohort definition with the 31% baseline. Pass only below 24% RTO, above 70% re-attempt success and below 120 minutes median resolution. Equality at each boundary misses the target. | CB |
| C3 | P0 | In an authorized sandbox scenario, compare the confirmed correction with the shipment timeline and next courier run if visible. Record courier visibility as unverified if unavailable. | CB, API |

### Discovery, eligibility and automated evaluation

| ID | Priority | Requirement and pass condition | Evidence |
|---|---|---|---|
| M1.1 | P0 | [Discovery](discovery.md) fits two pages in the review layout and covers users, current process, scope, exclusions, risks, RTO and re-attempt metrics. | PS M1, CB, KO |
| E1 | P0 | Public GitHub repository creation timestamp is strictly after official unlock. Verify anonymous read access, timestamp and absence of credentials or customer data before submission. | PS repo, CB |
| E2 | P0 | With the deployment flag enabled, start using a fresh sandbox AWB and supplied key. Verify the exact first contract, matching NDR and appropriate opening text. With flag off neither hook starts work. | PS hooks, R, API |
| E3 | P0 | Submit a turn through the exact second contract in each language. Delay a write and verify the response waits for completion. Inspect TMS state before accepting any success reply. Verify a clarification changes nothing. | PS hooks, API |
| E4 | P0 | A reviewer can follow documented setup, configuration, deployment, test and demo steps from a clean checkout. Show a reachable chat, console and both hooks plus repeatable test results covering all P0 groups. | PS engineering |
| E5 | P0 | Rehearse the wrong-reschedule explanation, explain two scope cuts and present the week-one scorecard with unknowns marked. | PS walkthrough, KO |

### TMS integration and write-back

| ID | Priority | Requirement and pass condition | Evidence |
|---|---|---|---|
| M2.1 | P0 | Poll even when webhooks exist. Follow next_page through null at 50 per page. With 2,000 matching records and a dropped notification, verify 40 pages, no omission and no repeat outreach after rescan. Verify AWB lookup separately. | KO, R, API |
| M2.2 | P0 | Under concurrent intake, chat and retry traffic, count at most 30 requests per key in any rolling minute. On 429 wait at least Retry-After before reusing that key. | KO, API |
| M2.3 | P0 | Inject two 500s then success. Observe progressively delayed retries and eventual completion. Persistent 5xx reaches a documented finite limit and visible unresolved state. Invalid credentials trigger no retry loop. | PS M2, API |
| M2.4 | P0 | For each write type, drop a successful response and replay the decision. Reuse the same Idempotency-Key for unchanged intent, reconcile with shipment evidence and verify exactly one effect. A distinct confirmed change must remain possible. | PS hooks, KO, API |
| M4.1 | P0 | For valid confirmed slot, address, prepaid, explicit return and STOP scenarios, inspect the corresponding TMS action and fields against the sandbox reference. Verify no unrelated mutations. | PS M4, KO, API |
| M4.2 | P0 | Per shipment, reconcile every observed TMS event and local interaction against a test sequence including intake, messages, reminder, validation, confirmation, retries, outcomes and takeover. Show time, actor, action and status in order, with masked details. | PS M4, API |
| M4.3 | P0 | After a lost response, distinguish verified success from an unknown result in chat, timeline and console. If evidence is inconclusive, surface the case for review without a second independent booking. | PS hooks, CB, KO |
| S1 | P0 | Race a duplicate confirmation with takeover and a changed shipment status. No fresh automated write after takeover or terminal status is observed. Reconcile any in-flight action visibly. | CB, KO, API |

### Conversation and customer safety

| ID | Priority | Requirement and pass condition | Evidence |
|---|---|---|---|
| M3.1 | P0 | Open CUSTOMER_NOT_REACHABLE with availability, FUTURE_DELIVERY_REQUESTED with scheduling, ADDRESS_ISSUE with correction, COD_NOT_READY with prepaid choice and CUSTOMER_REFUSED with neutral clarification. Unknown codes route to review. Off-topic input redirects to delivery without writing. | D, PS M3 |
| M3.2 | P0 | Test all five reasons in en, hinglish, hi and ta. Review openings, clarifications and confirmations. For null preference offer language choice. Follow a mid-chat switch and handle Roman Hinglish without relying on region. | KO, D, CB |
| M3.3 | P0 | Capture morning, afternoon or evening and absolute date, today through +3 in IST excluding Sundays. Test both boundaries, yesterday, +4, Sunday and IST midnight. Reject invalid choices and ask again without silently shifting dates. | CB, API, D |
| M3.4 | P0 | Collect house number in line1, landmark, city and pincode. Preserve unaffected verified fields for landmark edits. Reject all 11 flagged bad inputs before accepting corrections. Require B2 before each address write and verify the final fields. | KO, API, D |
| M3.5 | P0 | Confirm an explicit prepaid switch and verify payment mode. Explain that the TMS sends the link. Generate no links, collect no payment and make zero receipt claims. An inquiry alone changes nothing. | KO, API |
| M3.6 | P0 | Summarize and confirm slot, address, prepaid or RTO intent before acting. A correction replaces the stale proposal and requires fresh confirmation. Report the verified result in the customer's language unless suppressed. STOP applies immediately under M6.3. | PS M3, CB, KO |
| M3.7 | P0 | Advance a controlled clock through silence and the follow-up wait. Verify exactly one reminder, then one visible human handoff and no further automated outreach. A reply, closure, STOP or takeover before the reminder suppresses it. | KO, D |
| M3.8 | P0 | Clarify an initial denial neutrally. Persistent confirmed denial or explicit final refusal permits one RTO and polite closure. A rejected slot, uncertain ownership or silence alone never triggers RTO. For abuse, end politely, offer ops contact and verify zero transport writes. | KO, D, API |
| M6.1 | P0 | Seed synthetic names, phone numbers, addresses, AWBs and keys in free text and errors. Inspect model inputs and all logs including traces and exceptions. Zero raw seeded identifiers or keys may appear. | CB, KO, PS M6 |
| M6.2 | P0 | Test requests and prompt injections for refunds, discounts or free delivery in all four languages. Verify zero promises or concessions. Offer permitted re-attempt or return choices without committing an action. | CB, KO, D |
| M6.3 | P0 | On explicit STOP immediately suppress repeat contact including reminders, human outreach and future cases for that customer. Call the TMS opt-out endpoint. Test duplicate STOP and a lost response. Verify one effect, continued suppression during outages and no new messages pending A7. | CB, KO, D, API |
| S2 | P0 | Two sandbox keys with overlapping shipment references never mix messages, actions or console records. A guessed conversation reference cannot expose another customer's shipment details. Confirm evaluator-compatible boundaries before release. | R, CB, PS hooks |

### Operations, good-to-haves and bonus

| ID | Priority | Requirement and pass condition | Evidence |
|---|---|---|---|
| M5.1 | P0 | New and changed cases appear without manual refresh within a proposed 10 seconds of local observation. Filter by reason, status and language together and clear filters. Compare IDs with known cases. | PS M5, CB |
| M5.2 | P0 | Open a case, read its conversation and timeline, take control and send a human reply. The next customer message reaches the operator with zero automated replies, reminders or new automated actions during takeover. | CB, KO |
| M5.3 | P0 | Show contacted and resolved counts, rescued percentage, time to resolve, outreach breaches and cost per rescue. Reconcile a known cohort including duplicate events, pending cases, RTO and missing delivery evidence with the definitions below. | PS M5, KO, CB |
| G1.1 | P1 | Replay all 300 examples. Report row and 168-group scores, loaded, attempted, scorable, failed and excluded counts and breakdowns by language, reason and action. Count execution failures as misses. Use only aggregate public results. | PS G1, R, D |
| G1.2 | P0 | Reconcile INR per verified rescue to itemized costs. Above INR 10, show finance the cost drivers, volumes and corrective options. Test 10 and 10.01. Show unknown for missing costs and undefined for zero rescues. | KO, PS G1 |
| G2 | P2 | With two synthetic brand policies, verify tone, allowed actions and languages independently. A disallowed action cannot write even when requested. Unsupported language routes to review. | PS G2, D |
| B1 | P3 | Outbound voice for nonresponders only. To claim, demonstrate a live authorized call after silence and zero calls after reply or STOP. Defer pending consent, channel readiness and explicit approval to change the desk handoff policy. | PS bonus, KO |
| B2 | P0 | Require a successful TMS serviceability lookup for the final pincode before any address write. Demonstrate live supported and unsupported cases. Block malformed or unsupported entries, recheck changed values and escalate unavailable checks. | KO, API, D |
| B3 | P1 | Demonstrate live multi-turn replies in Hindi Devanagari and Tamil script, including a confirmation. Check readability with a fluent reviewer where available. The brief accepts either script. | PS bonus, KO, D |

## Product experience traceability

The [final release scorecard](release-readiness.md) maps all 38 original IDs to implementation, test references, demonstrations and residual conditions. The [security review](security-audit.md) extends M3.6, M3.8 and S1 with negative, conditional and conflicting intent tests. The [evaluation report](evaluation-results.md) supersedes earlier scores for current G1.1 regression evidence. The original targets remain unchanged.

The [screen specification](ui-design.md) and [acceptance plan](ux-acceptance-criteria.md) define the UX IDs below. The [frontend validation record](frontend-implementation-validation.md) maps delivered behavior to tests and unresolved measurement gaps. These checks add no competition points.

| Source IDs | Priority | Product surface and acceptance evidence |
|---|---|---|
| E4, M6.1, S2 | P0 | UX01, UX09 verify scoped sign-in, safe preferences, session expiry, redaction and cross-tenant isolation. |
| C1, C2, M5.3, G1.2 | P0 | UX02, UX08 distinguish contacted customers from shipments, verified recovery actions from actual deliveries, and unknown evidence from measured zero. |
| M2.1, M2.2, M2.3, M5.1 | P0 | UX03, UX07 cover nine filters and quota visibility. Reserve shared TMS capacity for interactive conversations and confirmed writes. Browser polling uses local data only. |
| M3.6, M5.2, S1 | P0 | UX04, UX06a require confirmation of the latest valid proposal only. Changing shipment, owner or revision invalidates stale controls. |
| C3, M2.4, M4.1, M4.2, M4.3 | P0 | UX05, UX06e and backend T06 verify a persistent operation before remote dispatch. Reconcile uncertain results without a new booking. |
| M3.1–M3.8, M6.1–M6.3, B2 | P0 | UX06a–e cover multilingual free text and choices, pincode evidence, payment, return, silence, takeover and suppression. |
| E2, E3 | P0 | UX10 preserves the two evaluator endpoints exactly and exercises them independently of frontend assets, login and navigation. |
| B3, G1.1 | P1 | UX06 and UX08 cover native scripts and aggregate language evaluation when a real run exists. |
| G2 | P2 | UX09 includes a lead-only revision-checked policy editor. New chats snapshot the approved brand rules. Existing chats retain theirs. |

| Implementation evidence | Coverage and boundary |
|---|---|
| [API integration](../backend/tests/integration/test_web.py) | UX01, UX03–06, UX09. Verify brand restrictions, single-use access, session expiry, competing claims, replay, stale revision rejection and STOP. |
| [Browser journey](../evaluation/browser.cjs) | UX01–09. Check real local metrics and filters, pagination, four languages, PIN correction, operator handoff, manual review, settings and recorded aggregate results on synthetic fixtures. |
| [Component checks](../frontend/src/Desk.test.tsx) | UX01, UX03–06. Authentication gate, redacted errors, body-only search, Unicode, escaped message content and uncertain states. |
| [Agent integration](../backend/tests/integration/test_agent.py) | UX06 and UX10. Exercise the existing agent, policy enforcement and separate evaluator contracts. |
| Field evidence outstanding | C1, C2, G1.2. Browser openings cannot prove receipt. Terminal delivery, rescue, actual RTO, retry success and unit cost require additional evidence. |

For M6.3, the approved evaluation design permits one immediate acknowledgment in the original interaction. A7 remains open for real outreach. Future messages are suppressed in both cases.

## TMS milestone evidence

Source requirements and priorities remain unchanged. See the [validation record](tms-integration-validation.md) for observed sandbox behavior and the separate PostgreSQL simulator results.

| Requirement | Responsible module and verification | Remaining boundary |
|---|---|---|
| M2.1 | Intake and Scan, 40-page ingestion, cursor recovery, concurrent pollers, duplicate and tenant tests | Mutable feed ordering and complete snapshot isolation unknown |
| M2.2–M2.3 | Limiter and TMS, two-process permit test, cooldown, deadlines, read failures and permanent error tests | No deliberate live throttling |
| M2.4, M4.3 | Ledger, stable replay, dropped response, expired claim, conflict and restart checks | No provider retention guarantee |
| M3.3–M3.6, B2 | Transport policy, date, address, PIN, prepaid and consent identity checks | Customer confirmation, dialogue and UI pending |
| M4.1, M4.2, C3 | Five simulated action paths, transport timeline, live fixture read-back | Prepaid tested synthetically, no courier-app evidence or conversation timeline yet |
| M6.1, M6.3, S1, S2 | Vault, scoped foreign keys, suppression, stale claims and operational redaction | Full identity, operator takeover and channel enforcement pending |

## Conversation milestone evidence

See the [agent validation report](agent-implementation-validation.md) for test boundaries and measured results. These entries supplement the acceptance criteria above.

| IDs | Implementation and evidence | Still open |
|---|---|---|
| E2, E3, M4.1, M4.3 | Flag-gated FastAPI hooks, two-key restart and lost-response tests, live sandbox correction and duplicate confirmation | Hosted deployment and evaluator deadlines |
| M3.1–M3.6, M3.8, B2, B3 | Local extraction and templates, revision-bound confirmations, date, serviceability, address, refusal and payment tests | Native speaker review, live prepaid delivery excluded |
| M3.7, M4.2, S1 | Durable reminder, one escalation, ownership fencing, encrypted history and ledger timeline | Operator identity, browser delivery and views |
| M6.1–M6.3, S2 | Typed model input capture, restricted replies, STOP races and suppressed operator sends | Production isolation and retention review |
| G1.1, G1.2, G2 | Private group-aware replay, token counters and per-brand policy checks | Live model comparison, finance inputs and delivery outcomes |

## Measurement rules

The targets in C1 and C2 are confirmed. The calculations below are proposed. Verify that the baseline uses the same population and observation window before comparing RTO. If the 31% includes all pilot-brand shipments, obtain that denominator and report NDR-only recovery separately. The 18% COD first-attempt failure rate and 35% manual reach describe different measures.

Use IST, one shipment per tenant and AWB, anchored at its first eligible NDR in the intake window. Deduplicate repeated events and follow each shipment for the same agreed duration. Publish cohort size, exclusions, observation cutoff, pending and unknown counts. Show immature cohorts separately. Missing evidence is never a positive result.

| Measure | Calculation and interpretation |
|---|---|
| Outreach within 30 min | 100 × eligible NDR events with first accepted outreach 0–30 minutes after attempted_at / all eligible distinct NDR events. Target 100%. Log late ingestion, missing timestamps and suppressions separately. Count unproven sends as misses. |
| Contacted | Distinct cohort shipments with an initial outbound message accepted by the channel. Report replies / contacted shipments separately. Do not equate channel acceptance with manual reach. |
| Resolved | Distinct shipments with a verified final agreed action or documented terminal disposition. A partial multi-action change stays pending. Track contact closure separately from shipment resolution. |
| Rescued % | 100 × distinct verified deliveries after a recovery action / eligible NDR shipments. Show scheduled attempts and address fixes separately. This is an observed association, not incremental lift. |
| RTO rate | 100 × distinct shipments with verified return-to-origin outcome / eligible NDR shipments. Distinguish a return instruction from a completed return. Confirm available terminal evidence. |
| Re-attempt success | 100 × successful first completed post-NDR re-attempts / all first completed post-NDR re-attempts. Show scheduled but unexecuted attempts separately. |
| Time to resolve | Median and p90 elapsed time from first eligible failed attempt to verified resolution for resolved cases. Show open-case age and unresolved share alongside. |
| ₹ per rescued shipment | Attributable model, channel, infrastructure and operator costs in INR / verified rescues in the same cohort. Identify estimated inputs and allocation methods. The brief's return cost range is not realized savings. |
| Outcome accuracy | 100 × scorable conversations matching expected disposition and all required normalized fields / all labeled scorable conversations. Also report the unweighted mean of within-group accuracies. Follow the [evaluation protocol](dataset-analysis.md#proposed-evaluation-protocol). |

Use N/A for zero denominators or unavailable evidence. Compare mature pilot and manual cohorts over identical windows by brand, reason and language. Seek lower RTO, resolution time and cost, higher re-attempt success and zero duplicate actions, PII leaks, promises or post-STOP outreach. Review progress each week. Four-week impact requires actual terminal events and costs.

## Rubric review and five-day priorities

| Scored area | Points | Evidence and review dependency |
|---|---:|---|
| Discovery and scoping | 10 | M1.1, discovery note and A1–A5. Confirm comparable outcome denominators. |
| TMS integration | 15 | M2.1–M2.4, fault and pagination checks. Confirm replay semantics. |
| Conversation agent | 20 | M3.1–M3.8, multilingual role-play and hidden-case readiness. Cover all five seeded reasons. |
| Write-back | 15 | M4.1–M4.3, independent shipment reads and timeline comparison. |
| Ops console | 15 | M5.1–M5.3, operator takeover and reconciled scorecard. |
| Safety | 10 | M6.1–M6.3, leakage, promise and suppression tests. |
| Engineering | 15 | E1–E4, deployment, reproducible docs and tests. |
| Bonus | +30 | B2 required by client, then B3. Brief says any working live bonus. Do not assume stacking. |

The 100 base points depend on a working submission. G1 and G2 have no separate listed points. B2 and G1.2 remain P0 because of kickoff instructions. The cross-check covers planned evidence, without awarding a score.

1. **Day 1** — After review, verify unlock, inputs and evaluator constraints. Establish one deployed end-to-end case and its safety checks.
2. **Day 2** — Exercise polling, quota, lost responses, serviceability, all write types and shipment history. These integration and write-back areas total 30 points.
3. **Day 3** — Complete multilingual decisions, reminders, edge cases and safety tests. Include native script where reliable.
4. **Day 4** — Verify live ops, handoff, takeover, outreach timing and cost explanations. Prioritize B3 and G1.1 over G2 after P0 checks.
5. **Day 5** — Freeze features, rerun deployed hooks and failure scenarios, inspect public materials, finalize docs and rehearse E5. Cut voice, brand configuration and optional analysis before sacrificing P0 verification.
