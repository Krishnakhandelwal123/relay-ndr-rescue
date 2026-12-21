# PostgreSQL design • provisional

## Conventions

The proposed schema uses PostgreSQL 18. Each table has an immutable UUID primary key named id and a created_at timestamptz defaulted from database time. Every table except tenant has tenant_id UUID referencing tenant.id. Each parent exposes UNIQUE(tenant_id, id). Every arrow below is a foreign key including tenant_id. A child cannot reference another tenant's row. Enforce additional composite references for shared ancestry where indicated. All timestamps are timestamptz, absolute re-attempt dates are ISO dates inside the sealed payload, amounts are numeric(16,6) in INR. Fields are required unless marked ?. All U and I keys below implicitly start with tenant_id except explicitly global indexes. U means unique constraint or conditional unique index and I means index. Foreign key lookups receive indexes if no existing prefix covers them.

Text enums have finite CHECK constraints, counts are nonnegative, opaque references are UUIDs, and encrypted fields marked enc are bytea envelopes with key version, nonce and authentication tag. HMAC lookup values marked tag are bytea. JSONB is confined to bounded versioned policy, non-sensitive diagnostics or sanitized event attributes. No raw API dumps.

## Entities and relationships

```mermaid
erDiagram
    TENANT ||--o{ BRAND : scopes
    TENANT ||--o{ CREDENTIAL : uses
    TENANT ||--o{ CUSTOMER : scopes
    TENANT ||--o{ OPERATOR : authorizes
    BRAND ||--o{ BRAND_POLICY : versions
    BRAND ||--o{ SHIPMENT : ships
    CUSTOMER ||--o{ SHIPMENT : receives
    CUSTOMER ||--o| PREFERENCE : chooses
    CUSTOMER ||--o| SUPPRESSION : blocks
    SHIPMENT ||--o{ NDR : encounters
    NDR ||--o| CONVERSATION : opens
    CONVERSATION ||--o{ TURN : orders
    CONVERSATION ||--o| CONVERSATION_CONTEXT : maintains
    CONVERSATION ||--o{ MESSAGE : contains
    TURN o|--o{ MESSAGE : groups
    CONVERSATION ||--o{ PROPOSAL : drafts
    PROPOSAL ||--o| AUTHORIZATION : sealed
    MESSAGE ||--o{ AUTHORIZATION : evidences
    AUTHORIZATION ||--o| OPERATION : executes
    OPERATION ||--o{ ATTEMPT : records
    SHIPMENT ||--o{ EVENT : timeline
    OPERATOR ||--o{ ASSIGNMENT : claims
    OPERATOR ||--o{ COMMAND_RECEIPT : issues
    OPERATOR o|--o{ SESSION : authenticates
    CONVERSATION o|--o{ SESSION : restricts
    TENANT ||--o{ AUDIT : records
    CONVERSATION ||--o{ ASSIGNMENT : owned
    CONVERSATION o|--o{ JOB : schedules
    CREDENTIAL ||--o{ PERMIT : meters
    CREDENTIAL ||--o| SCAN : resumes
    EVAL_RUN ||--o{ EVAL_RESULT : scores
    CONVERSATION o|--o{ COST : incurs
    CONVERSATION o|--o{ MEASUREMENT : observes
```

For clarity implicit tenant relationships and secondary audit references are omitted in the diagram. The catalog is authoritative for proposed columns.

### Identity and intake

| Table | Additional columns | Constraints and access paths |
|---|---|---|
| tenant | slug text, kind text, active bool | Global U(slug). Kinds pilot, eval or test |
| credential | fingerprint tag, secret enc, key_version int, blocked_until time?, last_grant time?, expires time? | Global U(fingerprint) for one quota identity per key. Only a restricted resolver maps authenticated scope to tenant. |
| brand | external_name text | U(external_name) |
| brand_policy | brand → brand, revision int, rules jsonb, active bool | U(brand, revision), U(brand) where active |
| customer | contact tag, phone enc?, display_name enc? | U(contact) using normalized tenant-scoped contact. Missing identity blocks automatic opening. |
| preference | customer → customer, language text?, source text, updated time | U(customer). Unknown preference is null. |
| suppression | customer → customer, source_message → message, effective time, ack_message → message?, reason text | U(customer), U(ack_message) where present. Durable across shipments. |
| shipment | brand → brand, customer → customer, awb tag, awb_value enc, address enc?, payment text?, status text?, observed time?, version bigint | U(awb), I(customer,status), I(brand,status). Retain only necessary shipment facts. |
| ndr | shipment → shipment, external_id tag, reason text, attempt_no int, attempted_at time, status text, last_seen time | U(external_id), I(status,attempted_at), I(shipment,status). Hold conflicting shipment mappings. |
| scan | credential → credential, generation bigint, next_page text?, last_complete time?, lease_until time? | U(credential). Cursor is opaque local serialization of validated next_page. |
| permit | credential → credential, granted time, class text, request_id uuid | I(credential,granted), U(request_id) per network attempt |

In the catalog **time** abbreviates timestamptz, never a PostgreSQL time-of-day column. Bare relationship names denote UUID columns. Enforce unique parent membership with composite references, including a message's turn and conversation, a proposal's summary message and conversation, and the source customer for suppression. Validate longer relationship chains in the same locked command transaction.

### Conversations and write authority

| Table | Additional columns | Constraints and access paths |
|---|---|---|
| conversation | ndr → ndr, state text, locale text?, version bigint, owner_epoch bigint, next_seq bigint, last_activity time, resolved time?, eval_handle tag?, handle_value enc? | U(ndr), global U(eval_handle) when present, I(state,last_activity,id), I(locale,state) |
| conversation_context | conversation → conversation, revision bigint, last_question text?, facts enc, pending_fields text[], clarification_count int, updated time | U(conversation). Replace incomplete draft facts atomically with the matching conversation revision. Clear on closure or expiry. |
| turn | conversation → conversation, seq bigint, request_token tag?, input_digest tag, status text, lease_until time?, fence bigint, finished time? | U(conversation,seq), U(conversation,request_token) when present, I(status,lease_until). No uniqueness on text digest. |
| message | conversation → conversation, turn → turn?, seq bigint, sender text, kind text, body enc, template text?, sent time?, operator → operator? | U(conversation,seq). Partial U(conversation,kind) for opening and reminder. Sender and operator consistency check. |
| proposal | conversation → conversation, revision int, action text, draft enc, summary → message?, policy → brand_policy, expires time?, state text | U(conversation,revision), one active proposal per conversation. STOP has no summary. |
| authorization | proposal → proposal, evidence → message, payload enc, digest tag, epoch bigint, authorized_at time, authority text | U(proposal), U(evidence) for one logical decision per confirming turn. Require matching conversation. Immutable canonical bytes include only allowed fields. |
| operation | authorization → authorization, shipment → shipment, credential → credential, kind text, idem_key uuid, state text, generation bigint, lease_until time?, due time?, before_digest tag?, verified time? | U(authorization), global U(idem_key), I(state,due). Partial U(shipment) while business action is active or uncertain, excluding opt-out. |
| attempt | operation → operation, ordinal int, phase text, permit → permit, started time, finished time?, http_status smallint?, result text?, evidence tag?, baseline enc? | U(operation,ordinal), U(permit). Distinguish preflight, dispatch and verification. |
| event | shipment → shipment, seq bigint, source text, source_ref tag?, actor_kind text, operator → operator?, operation → operation?, event_type text, occurred time, safe_fields jsonb | U(shipment,seq), U(shipment,source,source_ref) when reliable reference exists, I(shipment,occurred,seq). Append-only. |

An opt-out is a system-created proposal and authorization referencing the STOP message in the same transaction. It needs no model or customer reconfirmation. An unresolved business operation continues blocking competing writes in manual review. Derive operation shipment and kind from the locked authorization chain and enforce consistency in a database constraint trigger. Prohibit application updates to authorization, operation identity and proposal content after sealing. Revisions create new rows. Preserve a minimal encrypted preflight reference when the digest alone cannot establish a difference. Avoid storing raw timelines.

### Operations, access and measurement

| Table | Additional columns | Constraints and access paths |
|---|---|---|
| operator | issuer text, subject tag, role text, active bool | U(issuer,subject) |
| command_receipt | operator → operator, request_id uuid, digest tag, conversation → conversation, result_code text, result_revision bigint | U(operator,request_id). Commit with command. Recheck access on replay. |
| assignment | conversation → conversation, operator → operator, epoch bigint, claimed time, released time? | U(conversation) where released is null, I(operator,released) |
| session | token tag, purpose text, operator → operator?, conversation → conversation?, expires time, revoked time?, consumed time? | Global U(token), I(expires). Exactly one principal. Distinguish invitation, chat session and operator session. |
| job | kind text, logical_key text, conversation → conversation?, operation → operation?, due time, status text, attempts int, lease_until time?, generation bigint, last_error_code text? | U(kind,logical_key), I(status,due,id), I(status,lease_until). Use opaque IDs in keys. Reminder and escalation keyed separately by conversation. |
| audit | actor_ref tag?, actor_kind text, operation_name text, object_ref uuid?, outcome text, trace_id uuid | I(created_at), I(object_ref,created_at). Immutable administrative access and rejected actions. |
| eval_run | configuration_digest tag, corpus_version text, split text, seed bigint, model_revision text, started time, finished time? | I(corpus_version,split,started) |
| eval_result | run → eval_run, case_ref tag, group_ref tag, language text, reason text, action_label text, matched bool?, failure_code text?, latency_ms int, cost_inr numeric? | U(run,case_ref), I(run,group_ref). Private scoring context only. |
| cost | conversation → conversation?, source_ref tag, category text, units numeric, rate_inr numeric?, amount_inr numeric?, occurred time, basis text | U(source_ref,category), I(occurred,category). Distinguish measured, allocated and estimated. |
| measurement | conversation → conversation?, source_ref tag, metric text, value numeric, unit text, observed time | U(source_ref,metric), I(metric,observed). No free text labels. |

## Consistency and lifecycle

1. **Page transaction** — upsert unique NDRs, enqueue opening jobs and advance the cursor together. A crash rolls back the entire page. Inbox creation, initial acceptance event and reminder registration commit together after a suppression check.
2. **Turn transaction** — at READ COMMITTED lock customer → shipment → conversation → operation as applicable. Allocate sequence numbers under locks. Accept inbound, cancel silence timers and persist pending turn in one commit. STOP also creates suppression, invalidates unsent work across that contact and records unique opt-out work. All delivery paths check the customer row.
3. **Decision transaction** — verify version, ownership epoch, lease and consent. Seal payload, operation and recovery job with timeline event atomically. New messages wait on turn order except safety overrides. Recheck before dispatch. Retry deadlocks only for local idempotent transitions.
4. **Completion transaction** — compare lease generation, record evidence and event, update operation and turn, publish permitted inbox replies and cancel recovery work. Process death between remote commit and this transaction means uncertain, never automatic success.
5. **Worker claims** — use ordered [row locking with SKIP LOCKED](https://www.postgresql.org/docs/18/sql-select.html) for due jobs. Commit a short renewable lease and generation before execution. An expired lease permits reconciliation, never blind redispatch. Quota locks use separate short transactions. No network call under a row lock.

Apply [row-level security](https://www.postgresql.org/docs/18/ddl-rowsecurity.html) and tenant-scoped encryption to all roles and data paths per [security design](security-design.md). Do not cascade delete evidence during live operations. Run controlled retention purges after dependencies and disputes clear. Preserve necessary suppression tags and operation tombstones. Verify restore, duplicate prevention, cross-tenant constraints and concurrent updates on real PostgreSQL before deployment.
