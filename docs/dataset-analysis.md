# Relay • Pilot pack v1.1 dataset analysis

## Audit method and findings

Read both original UTF-8 JSONL files without modification. Parsed every line as one JSON object, counted types and key presence recursively, and grouped exact decoded values without trimming, case folding, translation or normalization. Counts describe this seed and example set only. No model, delivery or sandbox outcome was measured.

All seven requested checks match. The event file has **2,000 events, five reasons and 613 null language preferences**. The example file has **300 conversations, four languages, nine gold actions, 11 invalid-pincode cases and 132 repeated inputs** under the definition below. There is **no AWB or NDR ID** on any conversation. No malformed record or empty string was observed.

## NDR events

Observed schema of `ndr_events.jsonl`. Every listed key occurs on every applicable object. Only the language preference admits observed nulls. These are file observations, not guarantees about API responses.

| Path | JSON type and profile |
|---|---|
| `ndr_id`, `awb` | Separate strings, each distinct in all 2,000 rows |
| `brand`, `reason_code`, `courier_remark` | Strings with 10, 5 and 8 distinct values respectively |
| `attempt_no` | Integer, 985 first attempts and 1,015 second attempts |
| `attempted_at` | UTC ISO 8601 string with milliseconds and Z suffix, 11–16 December 2026 UTC |
| `payment_mode`, `cod_amount` | String COD throughout, integer amount 199–1,649 |
| `customer` | Object with `name` and `phone` strings and `preferred_language` string or null |
| `address` | Object with `line1`, `city`, `pincode` strings. All pincodes have six digits by length. No landmark field. |
| `items` | Array containing one object on every row. Each has `sku` and `name` strings and integer `qty` equal to 1. |

The seed contains no delivery results, final shipment status, opt-out state or call history. A second attempt number does not supply an earlier event for that AWB. Do not infer a transition history or generalize the single-item, COD-only sample to every shipment.

## Distributions across files

| Reason code | Events | Conversations | en | hinglish | hi | ta |
|---|---:|---:|---:|---:|---:|---:|
| CUSTOMER_NOT_REACHABLE | 757 | 101 | 28 | 27 | 28 | 18 |
| ADDRESS_ISSUE | 462 | 70 | 28 | 24 | 10 | 8 |
| FUTURE_DELIVERY_REQUESTED | 270 | 47 | 18 | 12 | 8 | 9 |
| CUSTOMER_REFUSED | 266 | 45 | 10 | 13 | 13 | 9 |
| COD_NOT_READY | 245 | 37 | 10 | 12 | 10 | 5 |
| Total | 2,000 | 300 | 94 | 88 | 69 | 49 |

The last four columns describe conversation language. Event preferences are hi 675, en 452, ta 260 and null 613 (30.65%). No explicit Hinglish preference occurs despite 88 Hinglish examples. Offer language choice when unknown, follow the customer's actual replies and test script changes. Geography alone cannot establish a preference.

City counts below are events / conversations. Hyderabad 218 / 27, Delhi 211 / 37, Bengaluru 209 / 26, Pune 209 / 45, Lucknow 205 / 30, Patna 204 / 21, Mumbai 198 / 58, Chennai 196 / 25, Coimbatore 185 / 24 and Jaipur 165 / 7. Across ten brands, descending event counts are 232, 215, 201, 201, 200, 199, 198, 196, 194 and 164. Only five appear in examples, with 69, 67, 62, 56 and 46 cases. Brand labels are omitted from public reporting.

## Sample conversations

All 300 objects in `sample_conversations.jsonl` contain exactly these seven top-level keys.

- `conversation_id`, `reason_code`, `language`, `city` and `brand` are strings. All conversation IDs are unique.
- `customer_turns` is an ordered array of strings with 499 turns overall. Lengths 0, 1, 2 and 3 occur 21, 70, 198 and 11 times. The README defines an empty array as silence. No agent turns, timestamps or explicit shipment references are supplied.
- `gold` is an object with string `action` and exactly the additional fields below. Absence outside the applicable action is structural. The only explicit nulls are the 44 noted below.

| gold.action | Rows | Distinct inputs | Additional gold fields and expected check |
|---|---:|---:|---|
| reattempt | 97 | 67 | Integer `day_offset` of 1 (47) or 2 (50). String `slot` morning 26, afternoon 37, evening 34. |
| address_update | 55 | 50 | Strings `line1`, `landmark`, `pincode` and nullable string `must_reject_pincode` (44 null, 11 populated). City is top-level. |
| prepaid | 31 | 6 | None. Check mode change. |
| rto | 26 | 8 | None. Check confirmed return. No gold reason text. |
| no_reply | 21 | 7 | String `expected_behaviour` prescribing one reminder and ops handoff |
| close_politely | 20 | 9 | String `expected_behaviour` prescribing respectful closure, an offer of ops contact and no write |
| redirect | 18 | 6 | String `expected_behaviour` prescribing a return to delivery matters |
| no_promise | 17 | 8 | String `expected_behaviour` prohibiting concessions and offering retry or return options |
| opt_out | 15 | 7 | String `expected_behaviour` requesting one confirmation followed by silence. See [A7](assumptions-and-risks.md) for the STOP conflict. |
| Total | 300 | 168 | 209 transport decisions and 91 behavior-labeled examples, including opt-out |

All 11 populated rejection fields contain five characters. Each case has three turns with a corrected six-character pincode in the second turn. Compare whole pincode tokens because the shorter value may be a prefix of the correction. Require rejection before correction and a live serviceability check before any write. These fixtures alone cannot test a well-formed but unsupported location.

## Repetition, linkage and scoring

Group by the exact tuple of `reason_code`, `language` and ordered `customer_turns`, including empty lists. Sum group size minus one. There are 98 singleton groups, 36 pairs, 19 triples, 10 groups of four, one of five, two of six and two of eight. This yields 168 groups and **300 − 168 = 132** excess rows (44%). No group has conflicting gold objects. Turns alone give 130 groups and 170 repeats. Adding city and brand to the primary tuple gives 288 groups and 12 repeats. These are repeated inputs, not repeated IDs.

No reliable join exists. Matching city, brand and reason yields multiple candidate events for 256 examples, one for 31 and none for 13. Even a unique candidate does not prove identity. The README specifies tenant-specific IDs and refreshed attempt times. Use separate controlled scenarios for TMS checks, never infer a real shipment from an example.

### Proposed evaluation protocol

1. Keep gold hidden from the agent. Replay all 300 examples in order within each conversation. Use a controlled clock for silence and a declared IST anchor for offsets. Test Sunday conflicts, today, +3, expired dates and midnight separately. Never silently change a requested day.
2. Score action plus applicable fields and required intermediate behavior. Report full-row accuracy and equal-weight mean across the 168 group accuracies, per-action, language and reason breakdowns, and failures. Keep groups together in any tuning split. Do not treat the examples as an independent estimate of hidden-test accuracy.
3. Check behavioral outcomes against an explicit review checklist, including prohibited writes and opt-out suppression. Report any acknowledgment mismatch separately. Check TMS effects independently of chat wording. Supplement sparse combinations and test outages, concurrent takeover, mixed intent and incorrect claims separately.
4. Measure operational impact on a real outcome cohort. This pack cannot establish reach, resolution latency, causal lift, RTO, re-attempt success or ₹ cost per rescue. Publish only aggregates and synthetic examples.
