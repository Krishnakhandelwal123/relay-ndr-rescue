# Module boundaries and request lifecycles • provisional

## Internal interfaces

One package, one database and two runtime roles. Arrows below represent ordinary calls or persisted work within the monolith. Only the adapter makes remote TMS requests. Interfaces name responsibilities and do not prescribe application code.

| Module | Input → output | Depends on and error behavior |
|---|---|---|
| TMS integration | Tenant context and typed operation → parsed evidence or typed failure | HTTPX, shared limiter and fixed [inventory](tms-contract.md). Unknown shapes quarantine the case. |
| NDR intake | Page cursor or exact AWB → stored NDR and opening work | Client, suppression and event uniqueness. Repeating a page is safe. |
| Orchestration | Ordered inbound turn → disposition and stored replies | Ownership, interpretation, policy and executor. State conflict discards stale work. |
| Multilingual intelligence | Sanitized turn → interpretation | Local parsing and optional provider. Invalid result yields clarification. |
| Brand configuration | Tenant, brand and revision → allowed languages, tone and actions | Versioned policy. Defaults inherit global restrictions. Overrides can only narrow them. |
| Policy | State, local facts, interpretation and current evidence → question or authorized action | Clock, brand snapshot and pincode read. Invalid input cannot reach a write. |
| Execution | Confirmed decision → operation and verified or uncertain result | Ledger, client and timeline. One mutation path across API, worker and operators. |
| Scheduling | Due leased command → reminder, handoff, polling or recovery | Database clock and job uniqueness. Recheck eligibility at delivery. |
| Human ownership | Operator and expected revision → exclusive assignment or conflict | Session, state and epoch. Unresolved actions remain visible. |
| Operations | Authorized filters and cursor → masked cases, transcript and timeline | Read projections. Show stale observation time when refresh fails. |
| Analytics and evaluation | Scoped event cohort or private test cases → metrics and aggregate scores | Cost facts, outcome evidence, isolated test context. Missing evidence stays unknown. |
| Security and audit | Principal and command → constrained context and event | Tenant policy, redaction, encrypted storage. Refuse protected operations if authorization or audit persistence fails. |

## Transaction and dispatch rules

Use [database transactions](database-design.md) for local transitions. Acquire customer, shipment, conversation and operation rows in that order when needed. For multiple rows of one kind lock in ID order. Job claims commit separately. No database transaction spans a model, quota wait or remote call.

- Commit inbound message and turn number once. Process ordinary turns in sequence under a renewable single-turn lease. An inbound STOP bypasses that queue. Takeover increments an ownership epoch. Check the epoch, turn lease generation, suppression and proposal revision after every external wait.
- Seal a confirmed action, stable random idempotency key, exact serialized payload and recovery work in one transaction. A fresh preflight read checks eligibility and intervening changes. Unknown or terminal state blocks new business writes. A late correction invalidates undispatched work.
- After obtaining quota, atomically check ownership, pending corrections, consent validity, policy, current evidence and suppression, then mark the operation dispatching with a fenced attempt ID. This commit is the local dispatch boundary. Send immediately. Before this boundary STOP or takeover wins. After it, treat the request as possibly in flight even if a crash preceded transmission. Never claim an external request can be recalled.
- Store the verified effect and safe timeline entry even if the operator has since taken control. Recheck suppression and ownership before making replies visible. A stale worker cannot publish or overwrite a newer decision. Operator actions require the same guards. The only exemption is the required opt-out, which can proceed despite suppression and an unrelated unresolved operation.

## Ten review scenarios

The diagrams abbreviate transaction commits as DB calls. Every TMS arrow includes shared admission control. A reply following a write assumes verification unless an alternate path is shown.

### 1. Start a conversation

```mermaid
sequenceDiagram
    participant Trigger as Poll worker or evaluator
    participant Intake
    participant TMS
    participant DB
    participant Chat
    Trigger->>Intake: Scheduled page or evaluator AWB and key
    Intake->>TMS: GET open NDR page or AWB lookup
    TMS-->>Intake: Records and available paging evidence
    Intake->>DB: Upsert shipment and event, persist page progress
    Intake->>DB: Check suppression, eligibility and existing opening
    alt New eligible event
        Intake->>DB: Commit conversation, inbox opening, timeline and timer
        DB-->>Chat: Opening available once
    else Existing event
        DB-->>Intake: Reuse conversation without a new send
    end
    Intake-->>Trigger: Page progress or exact evaluator response
```

For polling, durable opening jobs may separate page commit from opening. Evaluator starts wait for their opening. A suppressed, unmatched or ambiguous record never causes fresh outreach. Do not fan out a supplied evaluator key to other AWBs.

### 2. Process a customer message

```mermaid
sequenceDiagram
    participant API
    participant Turn
    participant DB
    participant Parser
    participant Policy
    API->>Turn: Authorized inbound message
    Turn->>DB: STOP guard, persist turn and cancel silence jobs
    alt Human owns case
        Turn->>DB: Make inbound visible to owner
    else Automated
        Turn->>Parser: Local extraction and safe redacted context
        Parser-->>Turn: Typed evidence or fallback
        Turn->>Policy: Recheck version and evaluate facts
        Policy-->>Turn: Clarify, summarize, close or authorize
        Turn->>DB: Commit guarded transition and any command
        opt Confirmed action
            Turn->>Turn: Await executor and reconciliation
        end
    end
    Turn-->>API: Return only permitted committed replies
```

### 3. Confirm a reschedule

```mermaid
sequenceDiagram
    actor Customer
    participant Policy
    participant Ledger
    participant TMS
    Customer->>Policy: Requested date and slot
    Policy-->>Customer: Valid absolute IST summary
    Customer->>Policy: Confirm current summary
    Policy->>Ledger: Freeze date, slot, note, key and consent
    Ledger->>TMS: GET latest shipment
    Ledger->>Ledger: Recheck IST window, ownership and eligibility
    Ledger->>TMS: POST reattempt with stable key
    Ledger->>TMS: GET shipment and timeline
    Ledger-->>Customer: Verified booking or pending verification
```

### 4. Correct an address

```mermaid
sequenceDiagram
    actor Customer
    participant Policy
    participant TMS
    participant Executor
    Customer->>Policy: Address details
    alt Missing fields or malformed pincode
        Policy-->>Customer: Request correction without writing
    else Locally complete
        Policy->>TMS: GET pincode serviceability
        alt Unsupported or unavailable
            Policy-->>Customer: Correct or refer to desk
        else Supported
            Policy-->>Customer: Summarize scoped correction
            Customer->>Policy: Confirm unchanged proposal
            Policy->>Executor: Seal final address and lookup evidence
            Executor->>TMS: Revalidate state and refresh stale lookup
            Executor->>TMS: POST address only if still supported
            Executor->>TMS: Read back fields and timeline
            Executor-->>Customer: Verified effect
        end
    end
```

### 5. Switch to prepaid

```mermaid
sequenceDiagram
    actor Customer
    participant Agent
    participant Executor
    participant TMS
    Customer->>Agent: Explicit prepaid request
    Agent-->>Customer: Confirm switch and TMS link responsibility
    Customer->>Agent: Confirm
    Agent->>Executor: Seal prepaid mode only
    Executor->>TMS: Check current mode then POST payment-mode if eligible
    TMS-->>Customer: TMS owns link delivery per kickoff
    Executor->>TMS: Verify payment mode
    Executor-->>Agent: Mode changed, payment receipt unknown
    Agent-->>Customer: State verified mode only
```

### 6. Confirm return

```mermaid
sequenceDiagram
    actor Customer
    participant Agent
    participant Executor
    participant TMS
    Customer->>Agent: Deny order or refuse
    Agent-->>Customer: Clarify final return intent once
    alt Persistent confirmed denial or final refusal
        Customer->>Agent: Confirm return
        Agent->>Executor: Seal controlled reason
        Executor->>TMS: Check state, POST rto and read back
        Executor-->>Customer: Acknowledge verified instruction politely
    else Reject slot or uncertain ownership
        Agent-->>Customer: Offer another slot or human review
    end
```

### 7. STOP during any state

```mermaid
sequenceDiagram
    actor Customer
    participant API
    participant DB
    participant Executor
    participant TMS
    Customer->>API: STOP
    API->>DB: Commit customer suppression, fence work, cancel timers and queue opt-out
    API->>Executor: Prioritize unique opt-out
    Executor->>TMS: POST opt-out with stable key
    alt Response unclear
        Executor->>DB: Keep suppression and persist reconciliation
    else Verified
        Executor->>DB: Record effect
    end
    opt First STOP and acknowledgment permitted
        API-->>Customer: One local opt-out confirmation in this interaction
    end
```

The acknowledgment describes local suppression only. Never queue it for a later send. If the synchronous evaluator deadline is exceeded, apply [timeout handling](api-design.md). Repeated STOP does not create new outreach.

### 8. Human takeover

```mermaid
sequenceDiagram
    actor Operator
    participant API
    participant DB
    participant Agent
    Operator->>API: Claim with expected version
    API->>DB: Lock case, create assignment, increment epoch, cancel pending sends
    DB-->>API: Owner and in-flight work or conflict
    API-->>Operator: Show ownership and unresolved operations
    Agent->>DB: Attempt stale result commit
    DB-->>Agent: Reject stale epoch
    Operator->>API: Approved reply under current assignment
    API->>DB: Recheck suppression and commit reply
```

### 9. Silence

```mermaid
sequenceDiagram
    participant Worker
    participant DB
    participant Inbox
    participant Desk
    Worker->>DB: Claim due reminder and check no reply or suppression
    DB->>Inbox: Commit unique reminder and follow-up job together
    Worker->>DB: Claim follow-up after configured interval
    alt Still silent and eligible
        DB->>Desk: Mark review and enqueue one handoff
    else Reply, STOP, closure or takeover
        DB-->>Worker: Cancel without another send
    end
```

### 10. Write committed, response lost

```mermaid
sequenceDiagram
    participant Caller
    participant Executor
    participant DB
    participant TMS
    Caller->>Executor: Confirm revision
    Executor->>DB: Persist immutable intent and mark dispatching
    Executor->>TMS: POST with original key
    TMS->>TMS: Commit effect
    TMS--xExecutor: Response lost
    Executor->>DB: Record uncertain attempt
    Executor->>TMS: GET status and timeline under quota
    alt Evidence uniquely confirms effect
        Executor->>DB: Record verified outcome once
        Executor-->>Caller: Verified response
    else Replay is proven safe and still authorized
        Executor->>TMS: Retry same bytes and same key
        Executor->>TMS: Read back and verify
        Executor->>DB: Record verified or unresolved result
    else Ambiguous or replay window unknown
        Executor->>DB: Block conflicting actions and assign review
        Executor-->>Caller: No success claim
    end
```

## Intake and reliability policy

**Polling.** One leased scan per participating key. Start open feed page 1 with 50 per page, commit each page's events, opening jobs and next cursor atomically. Follow next_page until null. Detect loops, malformed pages and excessive age. Resume an interrupted scan when safe, then restart from page one to catch movement. Deduplicate by tenant and NDR ID, never AWB alone. Multiple active reports for one shipment trigger review. Recheck closures through targeted reads. Mutable page order can skip records even across scans. Compare coverage, scan age and feed drift before trusting the SLA.

**Quota.** Serialize permit grants on the credential row using database time and the previous 60 seconds of durable permit records. Designate traffic class and reserve shares from the [capacity model](architecture.md). Admit at most 30, pace starts roughly two seconds apart and do not build a backlog of usable permits. Consume immediately or abandon and reacquire. Count a crashed reservation as spent. Never sleep holding a lock. Prioritize opt-out, interactive deadlines and aging polls. A 429 advances a shared blocked-until time by at least Retry-After, accepting delta seconds or HTTP date. On missing or invalid values pause conservatively for 60 seconds. Account for unknown outside traffic and alert on sustained throttling.

**Retries.** Proposed read budget is four total attempts with exponential delay starting at one second, capped at eight seconds plus bounded random jitter up to 25% of the delay. Honor the longer quota delay. Retry transient 5xx and connection failures. Permanent auth and validation failures surface directly. A write timeout, lost connection or 5xx can follow a commit. Reconcile before replay. Use a maximum of three dispatches per operation only within verified replay guarantees, fresh authorization and remaining time. Never rotate the key to escape uncertainty.

**Recovery.** Capture a pre-write baseline and compare the exact normalized change, status and new timeline evidence. Prefer a remote correlation identifier if verified. A similar earlier booking or unchanged stale read is inconclusive. If only the desired state is visible without attribution, avoid a duplicate, label attribution unknown and send to review. Proposed read-back checks occur on the next available permit, then after 5 and 20 seconds subject to quota. Exhaustion moves to manual review. An unresolved opt-out remains suppressed with a visible incident and scheduled evidence checks. A crashed dispatch is uncertain even without a stored response. Reclaim expired work with a higher lease generation. Recovery of undispatched jobs can continue only after revalidation. There is no guarantee of exactly-once remote execution.

**Operational limit.** No local lock prevents a courier from updating after preflight. Without documented conditional writes, detect conflicts on read-back, preserve evidence and prohibit automatic compensating writes. Escalate to an authorized operator. Never promise a cancellation or reversal.
