# HTTP boundaries • provisional

The two evaluator success contracts below are fixed by the competition. All other Relay routes, fields, status choices and limits on this page are proposals. The remote [TMS contract](tms-contract.md) is separate.

## Mandatory evaluator interface

```text
POST /api/eval/conversations
Request: {"awb", "tms_api_key"}
Response: {"conversation_id", "messages": [{"text"}]}

POST /api/eval/conversations/{id}/messages
Request: {"text"}
Response: {"messages": [{"text"}]}
```

These are the organizer's field lists. Preserve exact method, spelling, path, nesting and string fields with no wrapper. Both are synchronous JSON POSTs. Never require another header, tenant field, message ID, cookie or polling step. Register them only when the dedicated evaluation environment flag is enabled. With it off, both paths are absent, including from public schema. Scope the evaluation deployment to sandbox data and separate it from customer and operator sessions.

### Start

1. Validate request size and types without echoing the key or AWB. Resolve the supplied credential by a protected fingerprint, never a default tenant. Encrypt temporary credential material for restart recovery. Restrict use to the fixed sandbox host. Do not launch a tenant-wide poll.
2. Look up the requested NDR via the supplied key and AWB filter. Verify an exact, unambiguous match before opening. Scope the result to tenant and NDR. Concurrent starts converge on the unique conversation. Return its unguessable handle and persisted initial reply list. A repeated start never delivers a second opening. Suppression overrides replay of any outbound text.
3. Never fall back to a similarly named shipment, sample record or a different tenant. Missing or conflicting data yields a sanitized failure pending confirmation of evaluator error expectations.

### Turn

Resolve the handle to one conversation and credential. Validate text, apply STOP first, then commit an ordered turn. Wait for the state transition, any required TMS action and reconciliation, and committed replies. Return only that turn's ordered text entries. A clarification has no write. During takeover or suppression an empty messages list represents no reply. The first permitted STOP acknowledgment may describe local suppression once. It does not attest to a remote effect.

| Situation | Required behavior through these fields |
|---|---|
| Duplicate customer chat submission | Ordinary chat uses a client token. Evaluation supplies none. Coalesce identical in-flight repeats only when bound to the same pending turn and state. Preserve distinct subsequent turns, especially repeated denial. |
| Repeated confirmation | Only an active summarized revision can be consumed. Concurrent yes messages find one authorization and operation. Join the outstanding result or return an already verified status without rebooking. If unclear whether a new proposal was seen, require an explicit restatement of the changed details. |
| Identical text later | Never globally dedupe by text. An identical message after advancement could be a real response. A delayed duplicate is indistinguishable from new intent without a caller ID. Do not interpret an immediate repeated initial denial alone as proof of a new confirmation if delivery of the clarification is uncertain. |
| Request disconnect or restart | Durable turn and operation survive. A new request joins pending work when unambiguous. Recover committed replies for an identifiable retry without resending an inbox message. Unknown dispatch state enters read-back. Never start an independent replacement operation. |
| Response lost after successful write | Wait for evidence via the [lost-response procedure](low-level-design.md). Return normal success only after completion. An unresolved required write cannot produce a success response. |
| Hard deadline or unresolved dependency | Proposed non-2xx timeout/unavailable response with no sensitive content. Persist uncertainty, keep suppression active and reconcile under the original operation. Never silently return a successful queued result. The organizer has not specified deadlines or error shapes. |

Configure an internal deadline below the platform timeout after measuring evaluator tolerance, quota waits and provider latency. Do not manufacture a success to meet a deadline. STOP is durable before waiting on TMS. Never send a delayed acknowledgment after the interaction ends.

## Proposed web and operator routes

Same-origin HTTPS. Session determines scope. The browser never chooses a tenant, TMS key or arbitrary action URL. All mutation routes require CSRF protection except the initial scoped invitation exchange, which requires an allowed origin and single-use token. Read paths return authorized projections only.

| Route | Input and output intent | Guard |
|---|---|---|
| POST /api/chat/session | Exchange a single-use invite for a secure cookie and masked conversation view | Token expiry, consume atomically, no caching |
| GET /api/chat/messages | after_seq and bounded limit → ordered entries and cursor | Current chat session only |
| POST /api/chat/messages | text and client_message_id → committed replies and cursor | Unique token per conversation. On reused token with changed content reject conflict. STOP bypasses stale UI state. |
| GET /api/ops/login and GET /api/ops/callback | Operator identity redirect and session exchange | Approved issuer, PKCE, state and nonce |
| POST /api/ops/logout | Revoke session | Authenticated operator |
| GET /api/ops/cases | status, reason, language, brand, owner and cursor → masked rows, age, owner and version | Role and tenant filters |
| GET /api/ops/cases/{id} | Transcript, timeline, current proposal, owner, pending actions and revision | Audit access, redact fields by role |
| POST /api/ops/cases/{id}/takeover | expected_version and request_id → assignment and epoch | One active owner, conflict on stale version |
| POST /api/ops/cases/{id}/release | expected_version and request_id → released ownership and next safe state | Current owner or authorized lead. No automatic replay of old work. |
| POST /api/ops/cases/{id}/messages | template_id, validated parameters, epoch and request_id → committed human response | Owner only, suppression and promise checks |
| POST /api/ops/cases/{id}/review | operation_id, epoch, request_id and review choice → refreshed evidence or escalation | Authorized owner or lead. No arbitrary payload or force-success switch. |
| GET /api/ops/metrics | cohort dates and filters → counts, denominators, quantiles, INR breakdown and data freshness | Authorized tenant, separate test and pilot cohorts |
| GET /health/live and GET /health/ready | Minimal process and dependency readiness | No secrets, schema details or TMS calls |

For operator commands persist request ID and digest in a scoped command receipt, or reuse a unique state transition where explicitly sufficient. Check the expected epoch even when the interface looks current. Proposed ordinary statuses include 401 for missing identity, 403 for unauthorized action, 404 for unavailable scoped object, 409 for stale or conflicting intent, 422 for invalid input, 429 for local limits and 503 for a blocked dependency. Return allowlisted codes with opaque support references. Never expose provider bodies or raw validation inputs.

Use stable cursor ordering with a unique tie-breaker. Poll the active operator view every five seconds and customer messages every two seconds while visible, slowing down when idle. Browser refreshes read PostgreSQL only and never consume TMS quota. Mark stale views and recheck state on every mutation.
