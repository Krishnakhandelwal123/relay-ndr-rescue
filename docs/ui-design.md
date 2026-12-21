# Relay product experience • design review

This is a screen specification. All bracketed values are placeholders. Example copy is synthetic. No dashboard results or provider capabilities are implied. Read with [visual rules](design-system.md), [frontend boundaries](frontend-architecture.md) and [screen acceptance](ux-acceptance-criteria.md).

## Information architecture

| Priority | Surface | Primary user and goal |
|---|---|---|
| P0 | Sign-in and access recovery | Operator enters the correct tenant safely |
| P0 | Overview | Lead identifies backlog, integration risk and verified outcomes |
| P0 | Shipment queue | Desk finds a case by urgency, identity or state |
| P0 | Conversation workspace | Operator reads context, claims a case and replies or returns control |
| P0 | Review panel | Operator investigates an unverified or rejected operation |
| P0 | Customer chat | Recipient resolves the delivery issue, asks for help or stops contact |
| P0 embedded | Integration health, analytics and settings | Lead checks data freshness, cost and cohort evidence. Operator adjusts preferences. |
| P1 | Evaluation report | Reviewer inspects accuracy and coverage after an actual run |
| P2 | Brand policy | Lead reviews permitted actions, languages and tone |

Default desk landing is the queue. Leads land on Overview. Navigation has Overview, Shipments, Needs review and an account menu. Needs review opens a saved queue filter. Secondary features stay inside the relevant surface until their data exists. A separate customer layout contains no admin navigation.

## 1. Operator entry

```text
  Relay                                      [Theme]
  ---------------------------------------------------
             Dellivery operations
             Sign in to manage delivery cases
             [ Continue with work account ]
             [ Access or session message     ]
             [ Request access instructions  ]
```

Use a centered, narrow sign-in panel. The approved identity provider owns credential entry. After sign-in show organization, role and active operator in the shell. A wrong organization, expired session or denied role never exposes a partially hydrated dashboard.

## 2. Overview

```text
 Relay    Overview    Shipments    Needs review                     [Account]
 ----------------------------------------------------------------------------
 Operations overview       [Intake dates IST] [Brand] [Pilot / Sandbox] [Info]
 Last updated [time]  •  Observed through [cutoff]  •  [coverage and exclusions]
 ----------------------------------------------------------------------------
 [Pending handoffs]    [Late outreach]    [Uncertain writes]    [TMS status >]
 ----------------------------------------------------------------------------
 Customer contact                             Shipment decisions
 NDR events              [count]              Resolved shipments     [count]
 Customers contacted     [count]              Recovery actions       [count]
 Shipments contacted     [count]              Verified deliveries    [count]
 Response rate           [n/d]                Delivered after action [n/d]
 ----------------------------------------------------------------------------
 Outcomes                                               [View cohort details]
 Rescue rate       [n/d]      RTO rate [n/d]        Re-attempt success [n/d]
 Median resolution [time]     p90 [time]            Cost per rescue    [INR]
 [Pending outcome count] [Evidence unavailable reason] [Cost explanation >]
 ----------------------------------------------------------------------------
 [Daily cohort table or supported trend]              [Integration details >]
```

Lead with actionable exceptions. Selecting a backlog number opens its precise queue filter with the same scope. Outcome definitions expand in place. Use a table first, then a directly labeled Recharts trend only with observed time buckets. No trend arrows without a comparable previous cohort. Four-week goals appear as labeled targets, never as measured results. Clicking a metric without case-level supporting data opens its definition and evidence coverage.

### Metric dictionary

Use the [approved measurement rules](requirements.md#measurement-rules). All figures come from authorized server aggregates. **E** is the set of distinct tenant NDR IDs in the selected intake window. **S** is the set of eligible distinct tenant shipments anchored on their first eligible NDR in that window. Use IST dates, brand filters and an explicit observation cutoff. Separate pilot, sandbox and evaluation data. Show numerator, denominator, exclusions, maturity, unknowns and update time in accessible detail. Operational backlog and health are current snapshots and clearly labeled separately from historical cohorts.

**Empty rules** — An observed count can be 0 on a complete empty set. A missing source shows **Unavailable** with a reason. A zero denominator shows **N/A**. Incomplete final outcomes show a verified count and pending count when available. Withhold the headline rate until the cohort is mature and evidence is complete. Never infer a terminal result from a write. During refresh failure retain the last scoped snapshot with a stale label, never a substituted zero.

| Label | Definition and denominator or count universe | Server evidence | Empty or incomplete |
|---|---|---|---|
| Total NDR events | Count E, including repeated failures with different NDR IDs | NDR external key and attempt time | 0 if complete, flag scan gaps |
| Customers contacted | Unique customer IDs across S with accepted initial chat | Shipment customer relation and accepted opening event | 0 if none, unavailable if identity incomplete |
| Shipments contacted | Count C, the distinct members of S with accepted opening | NDR, conversation and sent opening | 0 if none. Does not prove reading. |
| Response rate | 100 × shipments in C with ≥1 inbound customer message after opening / count C, including refusal or STOP | Ordered inbound messages | N/A if C empty |
| Late outreach | Count eligible E with first accepted send over 30 minutes or still unsent after deadline. Show on-time / eligible E separately. | attempted_at, acceptance time and suppression evidence | Unknown times shown as unproven, never on time |
| Resolved shipments | Count S with verified final agreed action or documented terminal disposition. Exclude partial actions and contact-only closure. | Resolution event and resolved timestamp | 0 if complete and none |
| Verified recovery actions | Count distinct verified operations on S for re-attempt, address or prepaid. One shipment can have several. Exclude opt-out, RTO, retries and uncertain actions. | Operation ID, kind, verified evidence | 0 if none verified, show uncertain separately |
| Actual successful deliveries | Count distinct S with verified post-NDR delivery, regardless of intervention | Authoritative terminal delivery event and time | Unavailable without delivery feed |
| Delivered after action | Count R, members of S with a verified qualifying action before verified delivery. Show count R / count S. | Linked operation and subsequent delivery timestamps | Unknown order excluded and disclosed |
| Rescue percentage | 100 × count R / count S | Same ordered evidence | N/A if S empty, unavailable if delivery evidence absent |
| RTO rate | 100 × distinct S with completed return / count S | Verified terminal return evidence, excluding instructions alone | Apply final-outcome rule. Compare 31% baseline only on matching population. |
| Re-attempt success | 100 × successful first completed post-NDR re-attempts / all first completed post-NDR re-attempts for S | Attempt execution and result events | N/A with no executed attempts, pending slots separate |
| Median and p90 resolution | 50th and 90th percentiles of elapsed time from first eligible failure to verified resolution. One duration per resolved shipment with valid times. Show sample size. | attempted_at and resolved, server continuous percentile | N/A with no durations, flag excluded timestamps and unresolved age |
| Cost per rescue | Attributable model, channel, hosting and labor INR for S / count R | Cost ledger, allocation basis and delivery evidence | N/A at zero rescues, unavailable with missing costs. Above INR 10 show drivers and volume. |
| Pending human escalations | Distinct current cases awaiting desk review with no active owner in tenant and brand scope | Handoff events, conversation state and active assignment | 0 if none. Show oldest age if present. |
| Uncertain writes | Count distinct current operations awaiting verification or unresolved review within scope | Operation status and latest attempt | 0 if none, unavailable if queue stale |
| TMS health | Current per-key operational status, no percentage denominator. Show used permits / 30 over rolling 60 s, cooldown remaining, last complete scan age and unresolved count. | Permit, credential cooldown, scan, worker heartbeat and attempt summaries | Unknown before observation or with stale telemetry |

Health priority is unavailable on confirmed access failure or persistent outage, throttled during a known cooldown, degraded on recent retry or late scan, healthy only with fresh successful checks. Missing telemetry shows unknown. Proposed late scan threshold is two configured scan periods. Display the supporting timestamp and evidence. Never issue a TMS probe from the browser. No recovered revenue or savings estimate from the freight range.

## 3. Shipment queue

```text
 Shipments       [Search exact AWB] [Filters] [Sort]          [Refresh status]
 [Needs review ×] [Unassigned ×] [Age ×]                         [Clear all]
 ---------------------------------------------------------------------------
 Priority   Shipment / brand    Reason / language     Age    Owner    Action
 [level]    [masked reference]  [reason] [locale]     [age]  [owner]  [state]
            [contact state]     [conversation]               [outcome] [write]
 ---------------------------------------------------------------------------
 [Selected filter count]                       [Previous] [Next] [New cases]
```

Search submits an exact AWB through a protected body-based lookup. Clear it on leaving the queue. Never put AWBs in URLs, analytics or persistent history. Brand, failure reason, language including unknown, conversation status, recovery outcome, human assignment, NDR age, priority and TMS write-back status are server filters. Combine groups with AND and selected values within a group with OR. Include All, Mine and Unassigned. Offer age bands under 20 minutes, 20 to under 30, 30 to under 120 and 120+ since failure. Separate missing timestamps. Compute lateness using the strict outreach boundary.

Default to unresolved work. Proposed priority order is safety incident or ambiguous mutation, overdue outreach or unowned escalation, approaching deadline, then routine open cases. Break ties by earliest attempt and stable case ID. Opted-out cases appear in audit or reconciliation as needed with sending disabled. Show separate contact, action and delivery labels so “Contact stopped” can coexist with “Opt-out sync pending”. Unknown uses a clock, rejected an alert, escalated a person, verified a check and delivered a parcel. Keep the focused row stationary when updates arrive. Show a refresh affordance for changed ordering.

## 4. Conversation workspace

```text
 Relay / Shipments / [masked shipment]     [Brand]   [AI active / Owner] [Age]
 ---------------------------------------------------------------------------
 Queue  300 px          Conversation  flexible             Context  340 px
 [Search] [Filters]     [Reason] [Language] [Updated]      [Shipment] [Brand]
 [Selected case]        [Persistent ownership banner]      [Attempt] [Status]
 [Reason] [Age]         --------------------------------   ------------------
 [Owner] [Write]        Relay • [time]                     Latest change
                        [Opening message]                  [Old → proposed]
 [Next case]                              Customer         [Customer consent]
 [Reason] [Age]                       [Requested change]   [Write evidence]
                        [System event and local time]      [Take over]
                        [Uncertain write banner]           [Review evidence]
                        --------------------------------   ------------------
 [Load more]            [Approved reply] [Preview] [Send]  Activity timeline
                        [Return to AI]                     [actor • time]
```

Keep the shipment alias, brand and owner visible when scrolling. Separate customer, AI, human and system events with text labels. Staff see only permitted masked information. The latest change panel distinguishes draft, awaiting customer, confirmed, superseded, dispatching, uncertain, verified and rejected. Delivery evidence is a separate row.

- **Select** — Clear the previous detail, open the selected ID and wait for matching context before enabling controls. Cancel an open dialog and discard or explicitly resolve a dirty draft on navigation. Never transfer a draft across cases.
- **Take over** — Show the target shipment, current owner and any in-flight write. Claim once. Enable approved templates only after server acknowledgment. If another operator wins, show the actual owner and keep controls read-only.
- **Reply** — Preview the approved text in the recipient's locale with the masked target visible. Recheck case, owner epoch and current version at submission. Staff cannot confirm on behalf of the customer. No arbitrary refund, discount, free-delivery or payment-link text.
- **Return to AI** — Explain what will resume. Require current ownership and a fresh server check. Do not resume old timers, proposals or writes. Review uncertain actions first. Opt-out remains absolute.
- **Timeline** — Show observed time, actor, event, reason, requested change and verification outcome. Preserve order across repeated attempts and label unavailable evidence. Avoid raw provider responses.

## 5. Review and service interruption

```text
 [Back to case]    Check update • [masked shipment]       [Current owner]
 Requested         [Action summary]  [Confirmed time]     [Revision]
 Last known        [Prior state]     [Dispatch time]      [Latest read]
 Evidence          [Observed effect or reason unavailable]
 Next step         [Refresh evidence] [Escalate to lead]  [Close panel]
 Guard             Another booking is blocked while this is checked.
```

“Checking update” means a remote effect may already exist. “Rejected” requires a known rejection. “Verified” requires matching evidence. Reloading this panel never resends a command. Refresh requests server reconciliation under quota. Show an existing review as pending and disable duplicate clicks. On provider outage distinguish chat availability, model fallback and TMS availability. Preserve local takeover and STOP where the service can commit them. Do not claim a change was saved without evidence. No force-success or blind retry control.

## 6. Customer chat

```text
  Relay • Delivery help                  [Language]
  [Verified channel or identity guidance]
  ------------------------------------------------
  [Assistant name • time]
  [Reason-specific opening                 ]
                       [Customer reply • time]
  [Choose date] [Morning] [Afternoon] [Evening]
  [Review change                            ]
  [Absolute date IST • selected slot         ]
  [Confirm change] [Edit]
  [Inline status or correction request]
  ------------------------------------------------
  [Ask a person]                    [Stop messages]
  [Type a message…                         ] [Send]
```

Single-column, mobile-first web inbox with a calm neutral background and mint outgoing bubbles. Cap desktop reading width at 640 px. Respect safe areas and the software keyboard. Let quick replies wrap above the composer. Keep typing available during ordinary choice steps. Stop messages remains reachable during ordinary pending requests.

| Moment | Interaction and copy direction |
|---|---|
| Entry | Exchange scoped invitation first. Invalid, expired or wrong-recipient links display a generic assistance path without shipment details. Withhold sensitive details until identity policy permits access. |
| Opening | Unreachable asks when someone is available. Future delivery asks for date and slot. Address issue requests correction. COD not ready offers online payment. Refusal checks whether the customer wants a return or a different time. |
| Language | English, हिन्दी, Hinglish and தமிழ் choices remain accessible. For unknown preference offer a short language choice. Match the current language and script, preserving typed drafts during a switch. |
| Date and slot | Show today through +3 in IST with absolute date and weekday. Explain excluded Sundays. Choose morning, afternoon or evening and review the exact pair. Server validates again when confirming. |
| Address | Show labeled house or unit and address line, landmark, city and pincode. Preserve values on error. Use numeric keyboard with text semantics. Reject malformed entries, distinguish unsupported from temporarily unchecked and require positive serviceability before write. Review final permitted details. |
| Prepaid | “Switch to prepaid? Dellivery will send the payment link.” Offer Switch or Keep current mode. Never request payment credentials or imply receipt. |
| Return | Clarify a denial once. Show “Return this shipment?” with explicit Return shipment and Keep shipment choices. A refused time slot alone cannot start a return. |
| Help and STOP | Help requests human review with an honest waiting state. STOP and Stop messages take effect immediately without a confirmation dialog. One evaluation acknowledgment at most, then silence. No promotions or reopened composer. |
| Fault | Distinguish unsent message, pending decision and uncertain write. “We’re checking your delivery change. You don’t need to send it again.” Keep the latest verified state visible. |

## Journey wireframes

These annotated paths pair the changing screen content with the person or system responsible. Customer decisions always refer to the current summary.

### Normal recovery

```text
 CUSTOMER • Choose a slot      CUSTOMER • Review            DESK • Shipment
 [Date • weekday • IST]        [Date • afternoon IST]       [Masked reference]
 [Morning] [Afternoon ✓]       Change delivery time?         ✓ Booking verified
 [Evening]                     [Edit] [Confirm change]      ○ Delivery pending
 [Review time]                 [Type a correction]          [Open timeline]
```

```mermaid
flowchart LR
 A["Chat · Choose another delivery time"] --> B["Picker · Date and slot"]
 B --> C["Review · Absolute date IST / Edit / Confirm"]
 C -->|Edit| B
 C -->|Confirm current proposal| D["Chat · Saving change"]
 D --> E["Ledger · Persist then dispatch"]
 E --> F["Chat · New slot verified"]
 F --> G["Desk · Booking verified / Delivery pending"]
 G -->|Terminal evidence only| H["Overview · Delivered after action"]
```

### Lost response

```text
 CUSTOMER • Delivery help      DESK • Checking update       DESK • Outcome
 Your change is being checked. [Masked reference]           [Evidence time]
 No need to send it again.     Consent [time]               ✓ Booking verified
 [Ask a person]                Response missing             or
 [Stop messages]               [Refresh evidence]           ○ Still checking
                               New booking blocked          [Escalate to lead]
```

```mermaid
flowchart TD
 A["Review · Confirm change"] --> B["Operation stored · Remote response lost"]
 B --> C["Chat · Checking update / No retry button"]
 C --> D["Desk · Review evidence / Booking blocked"]
 D --> E{"Server read-back conclusive?"}
 E -->|Yes| F["Timeline · Verified once / Chat updated if allowed"]
 E -->|No| G["Desk · Escalate / Keep shipment on hold"]
 G -->|New evidence| D
```

### Invalid pincode

```text
 CUSTOMER • Edit address       CUSTOMER • Check location    CUSTOMER • Review
 House and street [kept]       Pincode [edited value]       [Address summary]
 Landmark [kept] City [kept]   [Checking…]                  [Landmark and city]
 Pincode [focus]               or                           ✓ Area supported
 Enter all six digits.         Area unavailable             [Edit]
 [Review unavailable]          [Change] [Ask a person]      [Confirm address]
```

```mermaid
flowchart LR
 A["Address · House / Landmark / City / Pincode"] --> B{"Valid format?"}
 B -->|No| C["Inline error · Focus pincode / Keep fields"]
 C --> A
 B -->|Yes| D{"Serviceable?"}
 D -->|No| C
 D -->|Unavailable| E["Cannot check yet · Ask for help"]
 D -->|Yes| F["Review corrected address / Edit / Confirm"]
 F -->|Edit| A
 F -->|Confirm| G["Recheck current evidence · Verify address write"]
```

### Human takeover

```text
 DESK • Claim                  DESK • You own this case     DESK • Release
 [Masked reference / brand]    [Same reference / brand]     [Same reference]
 Current owner [AI]            AI replies paused            [Pending work]
 [Outstanding action]          [Approved reply menu]        Resume AI replies?
 [Cancel] [Take over]          [Preview] [Send]             [Stay] [Return to AI]
                               [Return to AI]               [Blocked reason]
```

```mermaid
flowchart TD
 A["Queue · Needs human help"] --> B["Workspace · Check shipment and pending actions"]
 B --> C["Take over · Confirm target"]
 C --> D{"Claim granted?"}
 D -->|No| E["Read only · Show current owner"]
 D -->|Yes| F["You own this case · AI paused"]
 F --> G["Preview approved response / Send"]
 G --> H["Return to AI · Review outstanding work"]
 H -->|Clear and authorized| I["AI active · Old actions stay invalid"]
 H -->|Blocked| J["Continue review · Explain reason"]
```

## Secondary surfaces within five days

| Surface | Smallest useful version | Missing or restricted state |
|---|---|---|
| Integration health | Overview drawer with quota use, cooldown, last poll, worker freshness, provider state and oldest unresolved operation. Link to affected cases. | Unknown with timestamp. Never reveal keys or enable webhook registration. |
| Analytics and impact | Overview details table by brand, language or reason with sample size, uncertainty, cost components and observed outcomes. | Hide comparisons until matching cohorts exist. No invented savings. |
| Evaluation | Read-only authorized report showing run date, model revision, language, reason, numerator, denominator, 300-row and 168-group scores, holdout coverage and failures. | “No completed run” or no navigation until a real aggregate source exists. |
| Brand policy | Read-only effective tone, allowed actions and languages with policy revision. Future editing requires permission and conflict checks. | Clearly label inherited defaults. No simulated Save action. |
| Settings | Account menu for identity, role, theme, reduced motion preference and sign-out. | Follow system defaults. Never expose tenant credentials or editable safety policy. |
