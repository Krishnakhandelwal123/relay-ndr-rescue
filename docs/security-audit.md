# Security and safety review

## Trust boundaries

The public evaluator is a separate capability boundary gated by ENABLE_EVAL. The caller supplies a sandbox key once. Subsequent messages require possession of the opaque conversation handle. The HTTP client uses a fixed origin. Keep the evaluator off outside a controlled evaluation window, strip paths and bodies from ingress logs and apply admission limits before internet exposure. Wrong keys can still consume local tenant and encrypted credential storage before remote validation. Define retention, cleanup, budget limits and edge abuse controls before publication.

Staff and chat sessions use different cookie paths. [Access checks](../backend/relay/api/access.py) validate active tenant and user, expiration, cookie digest, origin and custom request header. The pilot supports one configured staff tenant, with brand restrictions enforced by the server. Staff get masked identifiers, protected address summaries and an allowlist of customer phrases. The customer's own thread can contain their private text. Single-use bearer links must be distributed privately. Tab identifiers are supplemental binding and cannot replace the HttpOnly cookie. Local HTTP testing does not demonstrate production TLS.

## Findings

| Priority | Evidence and disposition |
|---|---|
| P0 | Twelve of 100 independent scripted chats produced unexpected simulated changes before corrections. Conditional and negative intent could become a proposal and a following generic acknowledgment could execute it. Added ambiguity checks before proposal creation, reset draft fields and restricted implicit return confirmation to consecutive distinct order denials. Explicit STOP remains ahead of intent processing. |
| P1 | Two differently worded return requests could previously satisfy the persistent denial rule. The second request now needs explicit confirmation unless both turns are genuine denials. |
| P1 | Oversized age and maximum end date could overflow Python date arithmetic and fail a queue request. The projection now rejects them with HTTP 422. |
| P2 | Off-topic product recommendations could enter clarification. Broader topic recognition covers recommendation questions and native-script sports vocabulary. |
| Release gate | No edge throttling for anonymous evaluator creation, no demonstrated production secret rotation, automated expiry cleanup or audited invitation distribution. Public access remains unapproved. |

## Evidence and limits

- [Browser API tests](../backend/tests/integration/test_web.py) exercise unauthenticated requests, wrong origin, missing custom header, rotation, revoked and expired cookies, account throttling, brand filtering, lead privileges, identifier scope, stale customer tab, invite replay, competing claims and unauthorized commands. SQLAlchemy binds user values. Exact shipment search compares a keyed lookup tag, with no customer string interpolated in SQL.
- [Agent tests](../backend/tests/integration/test_agent.py) exercise suppression, takeover, outages, concurrent confirmations, stale revisions, reminders and correction. Local STOP is committed before transport. A failed opt-out can need manual review. A booking already in flight may still commit. Suppression follows the matching normalized identity available in one tenant. It cannot establish that unrelated phone numbers belong to one person.
- [Frontend checks](../frontend/src/Desk.test.tsx) cover escaped message text and sanitized errors. React renders shipment fields through text interpolation. The reviewed screens contain no raw HTML rendering requirement. A browser test of every possible hostile field and an external penetration assessment remain out of scope for the evidence.
- The [provider boundary](../backend/relay/intelligence/provider.py) uses only typed language, cue, missing-field and pending enums. Customer strings cannot be inserted into the model input through those fields. Credentials travel to their intended API via authorization headers. Model output cannot grant consent or choose arbitrary write fields. Runtime application logs use request IDs and status. Synthetic canary assertions cover representative logs and payloads. Live model capture and deployment proxy logging remain unverified.
- Policy owns refund, free-delivery and discount refusals. The TMS owns payment links. The agent cannot grant a concession. The test corpus covers specific expressions, without proving multilingual safety for every spelling. Retain human escalation, monitor unexpected mutations and suspend automatic changes on any confirmed unauthorized effect.
