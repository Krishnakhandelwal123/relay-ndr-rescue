# UX acceptance plan • design review

Proposed checks for [wireframes and journeys](ui-design.md) using the [design system](design-system.md) and [frontend boundaries](frontend-architecture.md). These are acceptance targets, not executed tests. Use isolated synthetic fixtures and a controlled clock. T references map to the [system test suites](testing-strategy.md#acceptance-traceability).

## UX01 • Operator sign-in and session recovery

- **Purpose and layout.** Desk personnel and leads enter the correct organization using a centered provider sign-in panel and visible theme control.
- **Interaction and backend.** Begin work-account sign-in, complete callback, resolve session and role, then route to queue or overview. Logout revokes the server session.
- **States.** Loading shows a neutral access check. No membership shows access instructions. Failed login offers a safe retry. Success displays role and organization. Expiry removes protected content.
- **Safety and access.** No sensitive data before authorization. Tab reaches sign-in, errors receive focus and Back cannot reveal a signed-out view. Mobile stacks content and accommodates the keyboard.
- **Pass, T02/T15.** For anonymous, expired and unauthorized sessions, zero case details or cached conversations are visible. Switching tenants while requests are in flight never displays a previous tenant's result. Sign-out invalidates the session in a second tab on its next check.

## UX02 • Operations overview

- **Purpose and layout.** Leads triage workload and inspect business outcomes. Show cohort controls, current exceptions, contact and decision counts, final outcomes, health and cost details.
- **Interaction and backend.** Fetch scoped server metrics. Change brand or dates, inspect numerator and denominator, open pending handoffs, health or reconciliation and return to the same cohort.
- **States.** Use size-matched skeletons on first load. A complete empty cohort shows zero counts and N/A ratios. Missing evidence shows Unavailable with reason. An error retains only matching stale data. Success includes cutoff, coverage and refresh time.
- **Safety and access.** Use aggregate-only results. Every chart has a keyboard-accessible table. Provide explicit units and text labels. Mobile places urgent exceptions first and stacks metric rows without horizontal scroll.
- **Pass, T04/T14.** Independently recompute every [metric](ui-design.md#metric-dictionary). A fixture with two verified actions on one shipment and no final feed shows two actions and unavailable delivery metrics. Adding one subsequent verified delivery counts one rescue. A known empty delivery set shows zero deliveries. Check boundary values at exactly 30 minutes, 24%, 70%, 120 minutes, INR 10 and INR 10.01. Only the last cost triggers explanation. Changing scope while an older result is delayed never replaces the current cohort.

## UX03 • Shipment queue

- **Purpose and layout.** Operators find the right shipment using a labeled search, nine filters, sortable rows, priority, assignment, age, contact, outcome and write evidence.
- **Interaction and backend.** Use exact AWB lookup and scoped cursor pagination. Apply, clear and combine filters. Selecting a case opens its workspace. Preserve non-sensitive filters and scroll on Back.
- **States.** Loading keeps column labels. Distinguish no work from no matches. Offer Clear filters when applicable. Show stale age and retry on failure. Success shows matching rows and stable next-page controls.
- **Safety and access.** Mask references, suppress search text in URLs and logs, and expose each case as a named link. Show status through icon and text. Mobile uses labeled cards and a filter sheet with Apply and Clear.
- **Pass, T04/T13/T15.** Exercise brand, reason, language including unknown, conversation state, outcome, assignment, age, priority and write status individually and together across at least three pages. In a stable fixture all expected IDs appear once. Test age boundaries and missing timestamps. A case change is discoverable within ten seconds of local observation in an active healthy tab. A refresh never steals focus or changes the selected case.

## UX04 • Conversation and ownership

- **Purpose and layout.** Desk agents coordinate customer help across queue, transcript and context. Keep target, owner, consent, pending operation and delivery status visible.
- **Interaction and backend.** Load matching case and timeline. Claim using the expected version, preview an approved response, send using the ownership epoch and release after checking pending work. Use authorized case, takeover, messages and release operations.
- **States.** Loading immediately removes the previous transcript. An empty history explains whether opening is pending. Show conflict, stale state or missing permissions inline. On success show the persisted owner and ordered timeline. Never enable sending from a loading or stale pane.
- **Safety and access.** New customer messages are announced without rereading history. Keep controls keyboard reachable and restore focus after dialogs. Only the customer confirms changes. On smaller screens show context in a drawer or separate view with the same pinned target.
- **Pass, T10–T13/T16.** Race two claims and a delayed AI reply. Exactly one operator wins and stale output cannot publish. Switch from case A to B while A loads and while an A draft is open. Zero A fields or commands may appear under B. A superseded summary cannot execute. Releasing never replays a previous write. STOP overrides ownership. Confirmed actions remain distinct from delivery status throughout.

## UX05 • Failed or uncertain write review

- **Purpose and layout.** Operators and leads compare target, intent, consent time, prior state, dispatch and read-back in a focused review panel.
- **Interaction and backend.** Open from an uncertain queue item, request fresh evidence or escalate under the current epoch. Server owns reconciliation and the persistent operation ledger.
- **States.** Loading shows “Checking update”. Missing evidence remains unresolved. A known rejection displays a correctable reason. Quota wait and TMS outage show the next permitted check when known. Success displays verified evidence and time.
- **Safety and access.** No manual success override, raw provider response, credential, duplicate booking or implicit retry. Announce a state change once. Mobile stacks evidence before actions. Closing returns focus to the case.
- **Pass, T05/T06/T12.** Drop a response after a successful simulated commit. Show no premature success or second booking. Repeated refresh uses the original operation and never dispatches a new mutation. Verify one effect under confirmed evidence. With ambiguous evidence, retain review and block conflicting changes after reload. An outage on the model side alone never reports TMS failure.

## UX06 • Customer delivery chat

- **Purpose and layout.** A recipient can fix delivery details, decline, request a person or stop contact. Present a scoped mobile transcript, language choice, quick replies, typed input, structured fields and a persistent help and stop area.
- **Interaction and backend.** Exchange the invitation, fetch ordered history and send text or a structured choice via the chat service. The server controls policy, confirmation, serviceability, write-back, suppression and ownership.
- **States.** Loading checks access. An empty valid chat waits for a reason-specific opening. Invalid links show generic assistance. Distinguish failed message submission, invalid input, unavailable pincode checks and uncertain remote changes. Verified success describes only the observed action. Opt-out disables continuing contact.
- **Safety and access.** Never display private details before authorized identity. Avoid exposing credentials, full customer records or arbitrary model text. Use labeled inputs, per-message language, visible keyboard focus and native-script wrapping. At 320 px the keyboard must not cover the composer or error feedback.
- **Pass, T07–T11/T15/T16.** Run five reasons in each of four languages, unknown preference, a mid-chat switch and free-text equivalents of quick replies. Check the following journeys on desktop and a mobile viewport.

| Test | Required observable result |
|---|---|
| UX06a • Reschedule | Show today through +3 in IST and all three slots. Reject Sunday and stale midnight choices. Edit a summary in another tab and try confirming the old one. No stale write occurs. Verified booking leaves delivery pending. |
| UX06b • Pincode | Reject all 11 flagged bad inputs, retain other address fields and focus the pincode error. Test well-formed unsupported and unavailable lookups. Verify house, landmark, city and final pincode before the only approved address change. |
| UX06c • Payment and RTO | Prepaid inquiry alone changes nothing. Confirmed switch states TMS link responsibility without claiming payment. Declining one slot produces no return. Confirmed final refusal or persistent denial permits a return instruction. Abuse closes politely without transport mutation. |
| UX06d • STOP and help | STOP during a pending turn is accepted independently. At most one immediate acknowledgment in evaluation and no later outreach. TMS failure cannot reopen contact after local commit. A help request creates visible desk work. Exactly one reminder precedes a handoff on continued silence. |
| UX06e • Lost response | Disconnect after write. Show uncertainty, retain safe help and suppress duplicate action controls. A verified result replaces uncertainty without adding another booking. Never indicate that a browser timeout canceled remote work. |

## UX07–UX10 • Supporting views

| ID | Scope and acceptance |
|---|---|
| UX07 | Health drawer shows rolling quota, cooldown, last complete scan, worker freshness and alert status from server evidence. With missing telemetry show unknown. Ten dashboard refreshes alone generate zero TMS requests. |
| UX08 | Analytics and evaluation expose counts, sample size and exclusions. No data produces no invented trend. Completed full-corpus report separates 300-row, 168-group and holdout results with language breakdowns and no transcripts. |
| UX09 | Settings allow system, light and dark choices and sign-out. Only non-sensitive preferences persist. Brand view, if enabled, shows effective restrictions and revision for the authorized organization, with no unsupported editing. |
| UX10 | Directly exercise both evaluator endpoints with browser assets unavailable. Keep exact bodies, wait for relevant write-back and prove no UI authentication dependency. With flag disabled, both routes remain absent. |

## Release review

Exercise 320, 390, 768, 1024 and 1440 px widths, 200% text zoom, keyboard-only use, screen-reader announcements, reduced motion, forced colors and both themes. Confirm visible focus, 44 px touch targets, no clipped Tamil or Devanagari, no horizontal page overflow and an accessible alternative to each chart. Test stale tab reconnection, browser Back after logout, synthetic PII canaries, expired links and network outages. Keep only sanitized evidence. No acceptance criterion is marked passed until executed.
