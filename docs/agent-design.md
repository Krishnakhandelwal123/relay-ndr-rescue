# Agent technical design • provisional

## Authority and review decision

The diagram's AI orchestrator is a deterministic turn coordinator. The model is a multilingual parser behind a narrow adapter. It cannot choose URLs, query a shipment, send text, run a tool, mark success or authorize a write. The return value of a model call is evidence. Only a policy decision bound to the active conversation revision and verified customer choice can produce an executable action. STOP has its own deterministic authority. See [execution and recovery](low-level-design.md).

This approach gives the desk an explainable reason for every booking. It sacrifices free-form fluency and some recall on unusual expressions. Reviewers should examine the confirmation rules, uncertainty behavior, language fallback and privacy boundary first.

## Proposed internal contracts

Strict Pydantic objects reject unknown fields, invalid enums, unbound references and oversized values. These shapes are internal and do not extend either evaluator contract.

| Object | Fields and invariants |
|---|---|
| RedactedTurn | language hint en / hi / hinglish / ta / unknown, failure reason, allowed missing fields, last question type, turn-local opaque references, sanitized current text and up to two previous sanitized exchanges. No identifiers or raw address history. |
| Interpretation | language enum, script Latin / Devanagari / Tamil / mixed / unknown, intent enum, optional secondary intent, polarity affirm / deny / unclear, evidence spans into redacted text, ambiguity flags, slot morning / afternoon / evening or null, date expression reference, address field references, optional confidence in [0,1]. No arbitrary body or tool field. |
| Intent | availability, reschedule, correct_address, add_landmark, prepaid_request, payment_question, deny_order, final_refusal, reject_slot, confirm, correct, stop, abuse, concession_request, off_topic, ask_human, unclear. Model STOP suggestions trigger local review of the source utterance. |
| Candidate | One of reattempt(date, slot, note), address_update(line1, landmark, city, pincode), prepaid(mode fixed to prepaid), rto(reason controlled locally), opt_out(empty payload). Incomplete suggestions carry missing fields and cannot execute. A reference resolves only inside its original tenant, turn and field. |
| Disposition | clarify, summarize, redirect, no_promise, close_politely, no_reply, handoff, suppress or execute. Includes approved template ID, locale, next state and reason code. A business action also needs a sealed proposal ID. |
| Authorization | Tenant, shipment, current NDR, proposal revision and digest, confirming message, ownership epoch, policy version, expiry and eligibility evidence. Opt-out substitutes the STOP event for consent. Reconstruct from trusted records at dispatch. |
| Result | Verified, rejected, uncertain or blocked plus internal evidence pointer. Only verified effects allow a success template. Never use a model confidence score as consent. |

The adapter accepts a schema version, deadline and a redacted turn. It returns an Interpretation or a typed unavailable/invalid result with provider, model revision, token totals and latency. Select one provider after private benchmarking and data handling review. Use strict schema output where supported and validate locally in all cases. No provider SDK session, remote memory, tool calling or automatic fallback to another processor.

## Conversation states

```mermaid
stateDiagram-v2
    [*] --> Active: eligible opening
    Active --> Collect: missing fields
    Collect --> Collect: clarification
    Active --> Confirm: complete proposal
    Collect --> Confirm: valid summary
    Confirm --> Collect: correction or refusal of slot
    Confirm --> Pending: unambiguous consent
    Pending --> Resolved: verified effect
    Pending --> Review: uncertain or conflict
    Pending --> Collect: known correctable rejection
    Active --> Reminded: silence
    Reminded --> Active: customer replies
    Reminded --> Review: silence continues
    Active --> Closed: abuse
    Review --> Human: operator claims
    Human --> Active: explicit safe release
    Closed --> [*]
    Resolved --> [*]
```

The diagram shows ordinary paths. **Global guards take precedence in every state**, including closed conversations receiving STOP. Suppression is a customer-level override independent of action status. Takeover is an ownership override that can interrupt any open state. A pending operation remains visible until reconciled. Do not restart automatically when ownership changes.

1. Normalize case, whitespace and punctuation locally. Check an explicit STOP command before queueing behind ordinary work. Suppress definite equivalent opt-outs in supported languages. Pause contact on ambiguous opt-out wording for review. Repeated STOP cannot produce a second acknowledgment.
2. When suppressed, ignore other intents. In human mode store the inbound turn and notify the desk without model invocation. A pending action cannot be replaced by a conflicting instruction until resolved.
3. Process abuse with a respectful closing and an offer of ops contact, with no shipment change. Handle unrelated content by redirecting to delivery. For requests for refunds, discounts or free delivery, decline any promise and offer only allowed options. Escalate unresolved mixed or contradictory instructions.
4. Extract evidence and merge into the active draft. Ask for the smallest missing field. For multiple changes, agree an order and process one at a time. Never infer a booking from an address update or a payment switch.
5. Send a localized summary of the exact action. Confirm only a clear response to that active summary with no correction, intervening question or conflicting intent. Explicit refusal of the order after a return clarification can confirm RTO. A recent yes to an unrelated question cannot. Bind consent to the summary shown, actor and revision. Proposed expiry is 15 minutes or earlier if date validity or ownership changes. Re-prompt on stale consent. A changed field invalidates previous consent and serviceability evidence.
6. Revalidate, seal and execute through the ledger. For uncertain results tell the user verification is pending when the channel permits, block new conflicting actions, and surface review. Never imply success based on generated text.

## Opening and validation policy

| Trigger | Required handling |
|---|---|
| CUSTOMER_NOT_REACHABLE | Ask about availability and preferred day and slot. Offer human assistance if unclear. |
| FUTURE_DELIVERY_REQUESTED | Ask when delivery works, without assuming an existing booking. |
| ADDRESS_ISSUE | Ask for house or unit number, address line, landmark, city and pincode. Preserve verified unchanged fields for a landmark-only edit. A missing city cannot be invented. |
| COD_NOT_READY | Offer switching to prepaid. Explain the TMS sends the link. A question is insufficient authority and a mode change proves no payment. |
| CUSTOMER_REFUSED | Clarify order denial versus an unsuitable slot. Ask once whether to return it. Persistent unambiguous denial after that question permits RTO. Never argue. Unknown reason or uncertain identity goes to staff. |
| No inbound reply | One reminder only after configured silence from accepted opening. On further silence create one desk handoff. Any inbound turn cancels initial-silence timers. No autonomous voice fallback. |

**Dates.** Use the injected server clock and Asia/Kolkata. Resolve relative phrases against receipt time. Show an absolute local date and slot, repeat the eligibility check at dispatch and never reinterpret a stored relative expression on retry. Today through +3 inclusive, Sunday excluded, no rollover to +4. Ambiguous phrases such as “kal” without directional context, unsupported times and unclear weekdays require clarification. Do not promise capacity the API cannot verify.

**Address.** Parse whole digit tokens locally as strings. The six-digit precheck is a proposal based on observed data. Reject a five-digit attempt before accepting a subsequent correction. Check the final complete pincode with TMS before writing. Block unsupported, unavailable or contradictory evidence. Recheck if the pincode changes or evidence expires. Neither a valid length nor a model guess proves serviceability. Render sensitive confirmations only in the scoped customer view with minimum necessary detail.

## Language, memory and failure boundaries

The [audit](dataset-analysis.md) found 613 missing preferences and 88 Hinglish samples. Use a supplied supported preference for the opening. Otherwise provide a short multilingual language chooser with a reason-specific prompt. Use script and local language cues on each reply, preserve Roman Hinglish and native Hindi/Tamil templates, and respect explicit switches. A short yes retains the previous language. Never infer a language from location alone.

Keep typed facts, previous question, confirmation revision, ownership and language in PostgreSQL. Local parsing replaces names, addresses, phone numbers, landmarks, pincodes, identifiers, links and credentials with scoped tokens. In address collection prefer a local form or local extraction. Withhold the entire turn if masking cannot be established. Never restore a model-supplied token outside the allowlisted scope. Render locally, never send restored data to the model. See [privacy controls](security-design.md).

Treat even courier notes as untrusted data. Never concatenate them into instructions. Reject invented references, malicious tool requests, unsupported intent combinations and output outside the schema. On timeout, malformed output, contradictory evidence or low certainty use a localized deterministic clarification or menu. After two failed clarification attempts offer desk handoff. STOP, clear menu choices and safe closures work without a model. Bound provider time and cost per turn. Never retry a mutation through a model loop.

## Benchmark before choosing a model

Use the [300-row protocol](dataset-analysis.md#proposed-evaluation-protocol) and [test plan](testing-strategy.md). Freeze the 168 input groups first. Allocate about 80% to development and 20% to a sealed holdout with a fixed seed, balancing language and action where feasible. Check repeated turn text across groups and co-locate identical nonempty scripts where possible. Record actual split counts and missing strata. The private scoring process alone reads gold. Keep held-out turns out of examples, prompt tuning and error analysis until the configuration is frozen.

Compare a deterministic baseline and at most two approved structured-output models on identical clocks, fixtures, budgets and prompts. Measure exact action and fields, intermediate policy checks, safe abstention, malformed outputs, unsupported writes, language quality, median/p95 latency and INR per turn. Review native-script samples with fluent speakers. Reject configurations with observed unsafe effects or privacy violations, then prefer group-balanced accuracy within measured budget and latency. Report the holdout separately from final all-300 descriptive replay. No model winner or cost is assumed.
