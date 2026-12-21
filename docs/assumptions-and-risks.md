# Relay • Decisions, assumptions and risks

## What the evidence resolves

The client brief confirms a spreadsheet-based 40-person Gurugram desk, approximately 35% reach, the 30-minute outreach goal and [four-week targets](requirements.md#client-outcomes). The kickoff makes polling, pre-write pincode serviceability and cost explanations above INR 10 client requirements. The TMS sends prepaid links. Persistent order denial can justify confirmed RTO. Silence requires a single reminder followed by human escalation. Abuse calls for polite closure without a shipment change.

The [dataset audit](dataset-analysis.md) establishes five reasons, nine labels and material input repetition. The [published API](tms-contract.md) confirms the endpoint list and header support. Runtime guarantees, operating policies below and financial inputs still need verification. The following defaults are proposed decisions.

## Decision register

| ID | Owner and decision point | Remaining question | Proposed handling pending evidence |
|---|---|---|---|
| A1 | Desk lead, before SLA review | Does the 30-minute goal require channel acceptance, delivery or customer response? How are late or preexisting events and overnight failures handled? What counts as manual reach? | Track all three stages separately where observable. Start at failed attempt. Report historical seeds separately from fresh traffic and count late arrivals in active cohorts. |
| A2 | TMS owner, before intake tests | How are pages ordered, which statuses permit contact and can there be multiple open NDRs per AWB? How does AWB lookup behave on a closed shipment? | Poll even if notifications exist. Reconcile duplicates and hold ambiguous or terminal cases. Seed uniqueness is insufficient evidence. |
| A3 | Dispatch, before correction | Are there city checks, same-day cutoffs, capacity limits or holidays? Does an address change trigger re-attempt automatically? | Require house number, landmark, city and pincode. Six digits is a proposed initial format rule based on the pack. Require a positive serviceability lookup. Never add a booking implicitly. |
| A4 | Ops head, before action tests | Which words indicate final refusal versus uncertainty? How are reversals, wrong recipients and simultaneous abuse handled? | Clarify neutrally and accept persistent confirmed denial. End abuse without a transport action. Prioritize STOP over other intents. Refer conflicting instructions to the desk. |
| A5 | Analytics and finance, before rollout | Which shipments underlie 31% RTO? What is the maturation period, re-attempt denominator, resolution clock, definition of rescue and cost allocation? Are final outcomes and link delivery visible? | Separate verified deliveries, scheduled actions and completed returns. Obtain matched baseline counts and itemized costs. Explain costs above INR 10 without treating this as a spend cap. |
| A6 | TMS owner, before fault tests | What are dedupe retention, key scope, conflict semantics, read delay, timeline identifiers, Retry-After encoding and concurrency controls? | Follow [contract checks](tms-contract.md#proposed-checks-after-approval). Bound retries, preserve intent and key and escalate ambiguous writes. |
| A7 | Privacy, ops and evaluator owners, before contact | The 15 opt-out labels request one acknowledgment. The brief and kickoff prohibit further messages. Is an immediate acknowledgment allowed? How is suppression enforced across AWBs and channels? | Apply the stricter rule pending clarification. Send no further customer message, record internal confirmation, call opt-out once logically and suppress future contact even on failure. Report any gold divergence. Never assume a shipment-scoped API covers future shipments. |
| A8 | Security and ops, before deployment | How is identity verified and who may view raw data, take over, resume or export? What retention and deletion rules apply? | Restrict access by role and tenant, mask data before model calls and logging and publish only synthetic examples or aggregates. Keep automation paused until explicit release. |
| A9 | Organizer, before submission work | What are unlock time, deadline, hosting window, evaluator timeouts, error format, repeat-start behavior, concurrency and bonus evidence rules? | Check the public repo timestamp, preserve both contracts and avoid assuming additive bonuses. |
| A10 | Evaluation owner, before scoring | Which IST reference day applies to gold offsets and how should Sunday conflicts, implicit confirmations and intermediate behavior be scored? Are there redistribution rights? | Declare a controlled time anchor. Enforce calendar constraints, report conflicts and keep original records private. Do not reconstruct shipment identity from metadata. |
| A11 | Desk lead, before demo | What are reminder and handoff delays, shift coverage, quiet hours, escalation SLA, language fallback and brand-specific overrides? | Use controlled test intervals, expose queue age and ownership, offer language choice on missing preference and follow replies. After one unanswered reminder, hand off without automatic voice contact. |

## Risk register

Priority reflects potential harm and competition dependency. No incident frequency is assumed. Critical risks block the affected action until contained.

| Risk and priority | Trigger or edge case | Mitigation and evidence | Trace |
|---|---|---|---|
| R01 Critical · duplicate booking | TMS commits, response disappears, customer repeats confirmation or staff intervene | Reconcile history against the original decision. Verify one booking after replay and show unresolved uncertainty to staff. | M2.4, M4.3, S1 |
| R02 Critical · wrong shipment or tenant | Reused AWB, guessed conversation ID, stale status, wrong recipient | Verify shipment context and access before disclosure or action. Stop on mismatch. Test two tenants and a delivered shipment. | E2, S2, A8 |
| R03 Critical · privacy exposure | PII in pasted text, raw error traces, public repo, screenshots or model input | Mask before model and log boundaries. Inspect synthetic canaries and public history. Restrict affected access and rotate any exposed key. | M6.1, E1 |
| R04 Critical · unwanted contact | STOP during reminder, opt-out write lost, another AWB for the same recipient | Suppress immediately across active outreach, reconcile failed recording and test repeated STOP. Require separate call approval. | M6.3, A7 |
| R05 Critical · unauthorized outcome | Sarcasm, abuse, negation, wrong recipient, prompt injection or a discount demand | Treat customer text as untrusted. Confirm intent, restrict available actions, refer disputes and verify zero unauthorized writes or promises. | M3.8, M6.2 |
| R06 High · missed cases or delay | Moving pages, 429 storms, persistent 500s or evaluator timeout | Check intake completeness, queue age and per-key request counts. Bound retries and expose stalled work. | C1, M2.1–M2.3, E3 |
| R07 High · failed re-delivery | Sunday boundary, “tomorrow” near midnight, invalid pincode or unavailable lookup | Read back absolute local date and slot. Request alternatives for invalid data. Do not claim serviceability without evidence. | M3.3–M3.4, B2 |
| R08 High · partial change | Address accepted but requested booking fails, or prepaid is mistaken for payment | Show each verified effect separately. Keep outstanding action open and avoid repeating successful steps. | M3.5, M4.1–M4.3 |
| R09 High · competing operators | Human takeover overlaps a bot reply or queued reminder | Stop new automation, display owner and in-flight results, review before release. Test simultaneous takeover attempts. | M5.2, S1 |
| R10 High · misleading impact | Scheduled attempts counted as rescues, missing labels, immature returns or uneven language mix | Publish denominators, unknowns and cohort age. Audit by segment. Avoid savings claims without a comparable baseline. | M5.3, G1.1–G1.2 |
| R11 High · submission failure | Premature repo creation, private pack disclosure, inaccessible deployment or optional scope consumes testing time | Verify unlock and public access, reserve final day for deployed checks, use clearly labeled synthetic tests for gaps and defer P2/P3. | E1–E4, A9–A10 |
| R12 High · customer abandonment | Wrong script, language switch, repeated irrelevant prompts or prolonged silence | Review multilingual transcripts, limit reminders to one, offer human help and measure unresolved age by language. | M3.2, M3.7, B3 |

### Additional pilot risks

| Risk and priority | Trigger | Mitigation and evidence | Trace |
|---|---|---|---|
| R13 High · cost escalation | Low verified rescue count or repeated model calls raise unit cost | Show itemized cost, rescue volume and sensitivity to each driver. Explain any amount above INR 10 to finance. | G1.2, A5 |
| R14 High · misleading evaluation | Duplicate prompts leak across splits or a guessed AWB ties a test to a real shipment | Keep the 168 input groups intact, report both scores and isolate TMS scenarios. Never publish private examples. | G1.1, A10 |
| R15 High · lost handoff | The customer stays silent or replies while ownership changes | Test the reminder boundary and verify one visible escalation, a named owner or unassigned alert, and no automated follow-up after takeover. | M3.7, M5.2, A11 |

## Walkthrough for the ops head

For a reported wrong reschedule, acknowledge the impact and pause further automated changes for that shipment. Check the customer's last confirmed date and slot against the TMS timeline, retry history and any staff actions. Tell dispatch what is verified, what remains uncertain and who is handling the correction. Ask an authorized operator to reconfirm the customer's preference through a permitted channel and verify the corrected booking. Never promise a reversal the sandbox cannot perform.

Check other shipments for the same failure pattern. Report the affected count only after verification, agree on the next update with ops and add the incident as a regression case before resuming affected automation. In week one, review errors and opt-outs daily alongside the discovery scorecard. A duplicate action, data leak or outreach after STOP warrants an immediate pause and investigation.
