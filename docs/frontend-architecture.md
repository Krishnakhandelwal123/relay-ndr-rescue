# Relay frontend architecture • design review

Use the [approved stack](architecture.md) and [HTTP boundaries](api-design.md). The React application presents server decisions and captures user intent. It cannot authorize TMS actions. The evaluator must work when the SPA, browser login, asset host and JavaScript runtime are unavailable.

## Route and component hierarchy

Proposed same-origin browser routes. Use a small History API route table with Back and Forward support, lazy feature bundles and server fallback for browser routes only. Never rewrite API or health failures to the SPA.

```text
Application
  ThemeProvider / LocaleProvider / RouteErrorBoundary
  /sign-in                     OperatorEntry
  /ops                         AuthorizedShell / Overview
    CohortControls / ExceptionLinks / MetricTable / HealthSheet
  /ops/shipments               QueuePage / CaseFilters / CaseList
  /ops/shipments/{caseId}      Workspace
    QueuePane / ConversationPane / ContextPane
    OwnershipBar / ApprovedReply / ProposalSummary / ActivityList
  /ops/shipments/{caseId}/review   Workspace / ReviewSheet
  /ops/evaluation              AggregateReport, when available
  /ops/brands                  EffectivePolicy, when available
  /chat                        InviteExchange / CustomerShell
    LanguageChoice / Transcript / QuickReplies / ChangeSummary
    SlotPicker / AddressFields / HelpAndStop / TextComposer
```

Health and analytics remain overview panels. Preferences and sign-out live in Account. Use opaque case IDs only, never AWBs. Invitation fragments are consumed before analytics or routing and removed immediately. Customer routes do not mount the operator shell, its queries or its cached data.

## Ownership of state

| Concern | Owner and invalidation |
|---|---|
| Authentication | Server session cookie, resolved membership and capabilities. Use separate chat and operator cookie scopes. Show a neutral gate until verified. Clear principals, pending UI and caches before changing scope. |
| Server data | TanStack Query in memory. Partition keys by surface, opaque session scope, tenant scope, resource, ID and normalized filters or cursor. Never include raw search terms, contact data, invitation secrets or credentials. |
| Navigation | Route owns selection. Keep only non-sensitive filter enums in search parameters. Browser history restores queue position and safe filters. Exact AWB search stays in an ephemeral form. Clear selection on logout. |
| Forms and dialogs | Component state keyed to case, proposal revision and ownership epoch. Reset on scope change. Keep invalid input only in memory. Never persist chats, shipment data or unsent drafts to web storage. |
| Server authority | Ownership, current summary, suppression, reminder eligibility, operation result, final delivery and metric calculations come from server facts. Client timestamps or disabled buttons never grant permission. |
| Appearance | Tailwind semantic tokens, shadcn/ui primitives and locally owned variants. Store only non-sensitive display preferences. Recharts loads on demand alongside accessible source tables. |

Use strict TypeScript discriminated states for loading, empty, available, stale, forbidden and failed. Model contact status, proposal status, operation status and delivery evidence independently. Validate wire data at the adapter. Unexpected values become unsupported or read-only. Never default an unrecognized status to verified. Share buttons, field errors, filters, sheets, status labels, timestamps and disclosure primitives. Keep customer and operator authorization logic separate.

## Web adapter boundaries

Use distinct typed clients for customer, operations and reports with same-origin credentials, request cancellation, CSRF checks and sanitized errors. The server owns HTTPX, TMS keys, policy, quota and model traffic. No browser SDK contacts the model or Dellivery. The [approved route proposal](api-design.md#proposed-web-and-operator-routes) supplies basic calls. These **additional web contracts require backend agreement** before development.

| Proposed addition | Why it matters |
|---|---|
| GET /api/ops/session | Resolve authenticated organization, role, capabilities, session scope and CSRF context without exposing secrets. |
| POST /api/ops/cases/search | Accept exact AWB in a protected, non-logged body with server-side filters and cursor. Return scoped masked cases. Use a short-lived search handle for paging if available. Suppress request-body capture. |
| Extend case list and detail projections | Include all nine filter dimensions, server-computed priority, age origin, owner epoch, version, latest proposal, operation evidence, terminal outcome, observation time and permitted actions. Support server filtering across pages. |
| Extend ordinary chat projections and messages | Return current summary reference, version, allowed controls and locale. Send the displayed proposal ID and revision on confirming turns, with client_message_id. A structured choice is equivalent to a customer utterance. Include ordinary text, help, language and STOP paths. Never accept raw TMS payloads from the client. |
| Extend operator messages and review | Require expected version and ownership epoch, plus the operation or summary reference when relevant. Return a conflict on mismatch. Only approved template IDs and validated parameters. |
| Extend metrics projection | Return evidence availability, scope, denominators, distinct contacts, qualifying actions, deliveries, costs, current health aggregates and timestamps. No customer-level data in reports. |
| Optional report projections | Add read-only authorized evaluation and brand views only when aggregates or effective policy are available. No private sample transcript access. |

### Confirmation and selection invariants

1. On selection, cancel old reads and detach pending confirmations. Never display a previous shipment's detail as placeholder for the next. A response must match tenant scope, case ID and a non-regressing revision. A late mutation result can update its original case only.
2. An operator action captures the target, expected version, actor epoch, action and request ID. Revalidate at submit and again on the server under locks. A changed target, revoked role or stale proposal closes the action and requires fresh review. No operator button substitutes for customer consent.
3. Customer buttons and typed confirmations bind to the most recent summary actually displayed. Editing any relevant detail supersedes it. Reject missing, expired or stale references on ordinary web confirmations and show the newest summary for a fresh decision. STOP always bypasses proposal validation.
4. Persist the sealed operation, stable key and recovery work **before remote dispatch**. The UI may show “Sending message” locally. It may show “Checking update” only for server-reported uncertainty or when unable to verify the result. It must never infer remote success from a sent bubble, accepted HTTP request or elapsed time.
5. Return verified action and actual delivery evidence as distinct fields. A successful booking must leave the delivery state pending until separately evidenced.

## Fetching, mutations and recovery

- Refresh visible queue and active case from local projections every five seconds and customer messages every two seconds by sequence cursor. Proposed metrics refresh is 30 seconds, health ten seconds. Background tabs pause periodic reads. On focus and reconnect revalidate authentication, permission, active case, owner, summary and suppression before enabling ordinary commands. Detect sequence gaps and refetch the scoped history. Polling cannot trigger TMS scans.
- Keep the last good result only for the same identity and filter set. Mark operational data stale on failed refresh or two missed intervals. Disable consequential controls, show last successful observation and a manual refresh. Preserve a visible STOP path. When offline, explicitly say STOP could not be submitted and offer retry after reconnection. Never claim suppression before durable server acknowledgment.
- Allow one bounded retry for transient projection reads, respecting server cooldowns. Do not automatically retry mutations or replay offline drafts. Freeze an in-flight request ID until resolved. A transport failure prompts a scoped reread. Resubmit only the same unchanged message under its original dedupe token when appropriate. Never POST another booking from a client retry. On reload recover server evidence before any decision.
- After takeover, reply, release, escalation or opt-out, invalidate affected detail, list and aggregates. Display operations on hold until the server confirms ownership or evidence. Refresh evidence queues server reconciliation under the shared per-key budget. Reserve interactive and confirmed-write capacity independently of polling. Browser refresh frequency cannot consume that budget.
- On 401 blank protected content and clear caches. On 403 show restricted access. On 404 clear selection. On 409 reload current state and require deliberate review. On validation failure focus the offending field. On a timeout distinguish an unsent message from an operation with unknown effect. Render a safe reference, never raw server text.
- Use a shell error boundary and feature boundaries for charts, chat, review and case detail. A broken chart falls back to the source table. A broken case pane disables case actions while preserving authorized navigation. No service-worker caching, session replay, client-side telemetry of message payloads or diagnostic dumps.

## Responsive and inclusive behavior

At 1200 px and above show three panes with a 300 px queue, flexible center and 340 px context. At 900–1199 px use queue and conversation plus a modal context drawer. Below 900 px show queue, conversation and context as stacked navigation with a persistent target and owner header. At 320 px reflow filters and summaries vertically and replace dense rows with labeled cards. No horizontal page scroll. Preserve safe areas, keyboard visibility, zoom and focus restoration.

Use semantic landmarks, skip links, native buttons, labeled forms and ordered history. Keep focus in a dialog until dismissed. Announce new messages politely, urgent errors once and no background refresh chatter. Use locale-aware date and number formatting with Asia/Kolkata, INR and explicit date labels. Use language tags en-IN, hi-IN, hi-Latn for Roman Hindi where appropriate and ta-IN, with English fallback fragments marked separately. Never transliterate user input automatically. Use translated message catalogs and server-approved templates. Preserve grapheme boundaries and avoid clipping native text.

## Mandatory evaluator isolation

These contracts are copied from the [evaluator specification](api-design.md#mandatory-evaluator-interface). They run on the backend under their existing environment flag. Never expose them in browser navigation or require UI sessions, CSRF tokens, extra fields or client polling.

```text
POST /api/eval/conversations
Request: {"awb", "tms_api_key"}
Response: {"conversation_id", "messages": [{"text"}]}

POST /api/eval/conversations/{id}/messages
Request: {"text"}
Response: {"messages": [{"text"}]}
```

The second request waits for processing including any applicable TMS write-back. The server binds plain-text evaluator confirmation to its latest valid conversational summary and guards ambiguous repeats. No frontend reference is required. Run direct HTTP contract tests with frontend assets unavailable, login disabled for the evaluator caller and the flag both on and off.

## Verification

Vitest covers typed state transitions, formatter edge cases, invalidation, stale selection, locale fallback and out-of-order responses. Playwright exercises the viewport, keyboard, authentication, two-operator races and customer journeys in the [UX acceptance plan](ux-acceptance-criteria.md). Backend suites prove dispatch order, quota isolation and operation uniqueness. A visual test cannot prove remote persistence.
