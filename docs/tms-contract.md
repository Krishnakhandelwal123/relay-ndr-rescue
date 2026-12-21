# Relay • TMS sandbox contract

The v1.1 README identifies [https://d2fx6o52qv8n2b.cloudfront.net](https://d2fx6o52qv8n2b.cloudfront.net). A read-only GET of the public documentation at `/` matched the supplied reference. No tenant, authenticated call, write or webhook registration was made. The two [automated evaluation hooks](requirements.md#evaluation-contracts) belong to Relay and remain separate from these 11 sandbox operations.

## Published inventory

The documentation uses field-list shorthand. Bare field names are placeholders, not runnable JSON. This inventory does not infer response bodies, required versus optional fields or status enums beyond what is shown.

```text
https://d2fx6o52qv8n2b.cloudfront.net
Auth: Authorization: Bearer <key>
POST /v1/sandbox/tenants {"name"}
GET  /v1/ndr?status=open|closed&page=1&per_page=50     NDR events, paginated (next_page null at the end); ?awb= for one
GET  /v1/shipments/{awb}                                shipment, status and timeline
POST /v1/shipments/{awb}/reattempt  {"date":"YYYY-MM-DD","slot":"morning|afternoon|evening","note"}
POST /v1/shipments/{awb}/address    {"line1","landmark","city","pincode"}
POST /v1/shipments/{awb}/payment-mode {"mode":"prepaid"}
POST /v1/shipments/{awb}/rto        {"reason"}
POST /v1/shipments/{awb}/opt-out    {}
GET  /v1/pincodes/{pincode}         serviceability
POST /v1/webhooks {"url"}           receive ndr.created events
POST /v1/sandbox/ndr {"reason_code","language","customer_name"}  create a fresh NDR for testing
```

## Confirmed operating constraints

- The tenant creation endpoint issues a key. The README says each key receives its own 2,000 seeded events, AWB and NDR ID prefixes and fresh attempt times. Use the supplied tenant key for evaluator traffic. Never expose a key in prompts, logs, source control or screenshots.
- The limit is **30 requests per minute per key**. A 429 carries `Retry-After`. Honor it and retry transient 5xx with backoff. The kickoff warns of dropped webhook events, so **poll even if webhooks are available**. Follow `next_page` to null. The AWB filter supports single-case lookup.
- For 2,000 matching rows at 50 per page, a full scan consumes 40 requests before shipment reads, serviceability checks, writes or retries. This exceeds one minute's quota. Count all traffic conservatively against the key and monitor outreach age from the failed attempt, including time before discovery.
- Writes accept `Idempotency-Key`. The TMS engineer confirms no deduplication without it. The competition explicitly tests a lost response after commit. The same logical action must retain its key and payload across retries. A new attempt at communication must never create a second booking.
- Re-attempt dates are today through today +3 calendar days inclusive in IST, excluding Sundays. Slots are morning, afternoon and evening. Recheck before submission. Sunday exclusion does not extend the window.
- The desk needs house number in line1, landmark and pincode. The address endpoint also lists city. Verify serviceability through the pincode endpoint before every address change. The TMS sends the payment link on switching to prepaid. No payment collection, refund, generic closure, escalation or cancellation endpoint is documented.
- For persistent confirmed denial or explicit final refusal, use the RTO action with a reason. STOP requires opt-out with an empty object and immediate future suppression. Abuse alone, silence and off-topic input authorize no transport mutation.

## Proposed checks after approval

These are acceptance conditions for Relay. Server guarantees beyond the published text remain unknown.

| Check | Live question | Required safe behavior |
|---|---|---|
| Authentication and errors | How is a key returned, scoped, expired or revoked? What do unknown AWBs, validation errors and authorization failures return? | Isolate tenants, redact secrets, stop on permanent failures and surface actionable errors. |
| Feed consistency | What wraps the records, what type is next_page, what order applies and what happens when status changes mid-scan? Can one AWB have multiple NDRs? | Compare repeated scans with a known inventory. No missed open cases or duplicate outreach. Route ambiguity to staff. |
| Throttling | Fixed or rolling window, counted failures, Retry-After units and shared limits across routes? | Exercise mixed reads and writes under a conservative rolling budget. Respect server delays, bound retries and show any SLA breach. |
| Idempotency | What is the retention time, scope across paths and tenants, key format, concurrent replay response and changed-body behavior? Are error responses cached? | Test identical replays and lost responses on isolated fixtures. Never reuse a key for changed intent or issue a fresh booking merely because a response disappeared. |
| Read-back | Does the shipment timeline expose a stable action ID, idempotency key, payload and commit time? How long until writes and closure appear? Is opt-out visible? | Compare pre/post state with the intended action. A timeout or stale read cannot prove failure. If the result cannot be established safely, mark uncertain, stop duplicate attempts and escalate. |
| Concurrent updates | Are versions, conditional writes or conflict responses available? What wins when a courier, human and agent update together? | Test competing corrections and a terminal transition during confirmation. Recheck state, halt on conflict and reconcile in-flight results. Do not assume atomic exclusion. |
| Action effects | Does an address or mode change also book a slot or close an NDR? Which transitions, notes, RTO reasons and regional slot restrictions are accepted? | Inspect each effect before another action. Never imply payment receipt, a booked slot or courier visibility without evidence. |
| Serviceability | What indicates unsupported, malformed or city-mismatched pincodes? Can a lookup become stale before submission? | Reject malformed input, require positive evidence for the final pincode and stop on lookup failure or address rejection. |
| Suppression and outcomes | Is opt-out shipment- or customer-wide? Are actual delivery, completed return and execution timestamps available? | Maintain suppression even during outages. Keep transport instructions separate from final delivery metrics and disclose missing evidence. |

A successful documentation read verifies the published text only. No runtime semantics or reliability results are claimed.
