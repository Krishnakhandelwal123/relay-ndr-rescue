# Relay conversation milestone • implementation and validation

## Architecture

This revision adds an internal [conversation service](../backend/relay/application/agent.py) and the two [FastAPI evaluator operations](../backend/relay/api/evaluation.py). A supplied sandbox key selects a single evaluation tenant. Lookups require exactly one open NDR for that AWB and a matching eligible shipment. No poll starts in response to an evaluation request. Existing ingestion, [quota and reconciliation](tms-integration-validation.md) remain the transport boundary. Only a fresh trusted authorization or explicit STOP can enter the ledger.

[Migration 0004](../backend/migrations/versions/0004_dialogue.py) adds four tables. `eval_secret` stores an encrypted sandbox credential. `chat` stores identity, ownership, epoch, current proposal, pending work, outcome, encrypted memory and initial-silence timers. `chat_message` holds sequenced encrypted turns, template references and inference counters. `chat_proposal` stores encrypted structured changes, revision, expiry, owner epoch, invalidation and the unique confirming message. Shipment events track transitions. No second dispatcher or general mutation API exists.

### Decision and state sequence

1. Initiate an eligible chat, write the reason-specific opening and enter waiting. A missing preference offers language choices. Local script and vocabulary cues update the locale each turn. Short acknowledgments generally retain the current locale. Default languages are English, Roman Hinglish, Hindi and Tamil.
2. Record inbound work under tenant, customer and chat locks. Cancel the initial reminder. A stored turn ID and lease protect processing across workers. Release locks for inference and TMS reads. Recheck ownership, suppression, turn and proposal before saving. An overlapping ordinary turn can return 409 while interpretation is in progress. STOP and takeover bypass it.
3. Collect details with [local extraction](../backend/relay/intelligence/extract.py) and [policy](../backend/relay/application/dialogue.py). Validate dates against receipt time in Asia/Kolkata. Today through +3 inclusive, no Sundays. Require morning, afternoon or evening. Relative wording in delivery context is interpreted prospectively and repeated as an absolute date. Unsupported or ambiguous choices prompt clarification. A rejected slot cannot authorize a return.
4. Preserve address fragments across turns. For a landmark-only change, read the current shipment and show the complete merged address. Reject malformed PINs and check serviceability before the proposal and again at execution. If a reused source address changed by confirmation, escalate. Address updates never imply a new slot. Conversion confirms prepaid mode only. The TMS handles the payment link.
5. Await confirmation of a unique proposal for up to 15 minutes. A correction invalidates its predecessor. A direct affirmative or a distinct, persistent denial after a return question may confirm. A question, model recommendation, identical denial or silence cannot independently confirm a return. Record confirmation and write-pending state with the ledger operation in one transaction. Check ownership and contact eligibility again at dispatch. Reconciliation reads independent evidence. Only a verified result produces a success template. Unprovable outcomes route to the desk.
6. The worker revisits expired turn leases, interrupted operations and due reminders. The provisional default is one in-app reminder after 30 minutes without any customer reply, then escalation after another 60 minutes. There is no silence-based RTO. No external send is performed. Evaluation does not backfill reminder texts into later message responses.

### Safety and ownership

- STOP runs before inference even after closure or takeover. One transaction suppresses the customer across local tenant shipments, invalidates proposals, cancels timers, reserves one same-interaction acknowledgment and submits the opt-out. A failed TMS write leaves suppression intact. An interrupted earlier action can still reconcile without sending a reply. A database outage cannot establish durable suppression and must fail closed.
- Human takeover records the operator, increments the epoch and invalidates unexecuted authority. Operator sends require that owner and an approved template. A previously dispatched request cannot be withdrawn. Conversations already owned by a human still record customer turns. Operator authentication, browser sessions and manual case resolution are separate work.
- Replies use [local templates](../backend/relay/intelligence/phrases.py). Abuse closes politely, concessions are declined, unrelated topics redirect and uncertain cases clarify or escalate. No model text reaches customers. Address summaries are sensitive and visible to the bearer of the conversation handle.
- A random 256-bit handle selects one conversation. Lookup uses a digest. Credentials, handle copies, payloads, context and messages use purpose-bound authenticated encryption. Keep a stable private vault key, redact paths before any public proxy and never log bodies or credentials. Evaluation has no browser login. Use a separate disposable database. No automatic credential retention or deletion policy is assumed.

## Provider decision and cost

The [typed adapter](../backend/relay/intelligence/provider.py) uses HTTPX with no new dependencies. AI_PROVIDER accepts `local` or `openai`. OpenAI is the configured provider. Missing OPENAI_API_KEY uses the local path. AI_MODEL defaults to `gpt-5.4-mini`. Only unresolved, recognized semantic cues go to inference. The wire schema admits enum values for language, ordered cues, pending action and missing fields. Names, addresses, payment data, credentials, shipment identifiers, numbers and raw customer text have no free-text slot. This limits recognition of unseen slang. The model may suggest a grounded question, redirect or handoff. It has no tool, delivery, authorization or text-generation authority.

| Official model reference | Standard USD per million input / output tokens | Decision |
|---|---:|---|
| [GPT-5.4 mini](https://developers.openai.com/api/docs/models/gpt-5.4-mini) | 0.75 / 4.50 | Default for a small structured classification task. Provider describes a faster high-volume model. |
| [GPT-5.4](https://developers.openai.com/api/docs/models/gpt-5.4) | 2.50 / 15.00 | Candidate for a future comparison if mini struggles with ambiguity. No measured advantage here. |

Both support [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs). OpenAI describes [multilingual support](https://help.openai.com/en/articles/6742369-how-can-i-use-the-openai-api-with-text-in-different-languages) generally. Neither published capability nor the local benchmark establishes quality for these four language varieties. No API key was available for live LLM testing. No remote model accuracy, availability or latency is claimed.

The adapter requests strict JSON Schema, disables response storage, caps generation at 320 tokens and applies a six-second overall deadline with at most two attempts for transport errors or 5xx. Refused, truncated, malformed, extraneous and contradictory outputs cannot authorize a write. Each customer message records available usage, provider status and elapsed inference milliseconds. Missing provider usage cannot support an actual billing estimate. Estimate standard uncached mini inference USD as (0.75 × input tokens + 4.50 × output tokens) / 1,000,000. Fallback replay used zero model tokens and incurred USD 0 model charges. Infrastructure and labor costs, INR conversion and verified delivered rescues are unknown. The client’s INR 10 explanation threshold cannot be assessed from this replay.

## Evaluator verification

The exact success shapes follow the [competition contract](requirements.md#evaluation-contracts).

```text
POST /api/eval/conversations
{"awb":"...","tms_api_key":"..."}
{"conversation_id":"...","messages":[{"text":"..."}]}

POST /api/eval/conversations/{id}/messages
{"text":"..."}
{"messages":[{"text":"..."}]}
```

Both routes are absent by default. With ENABLE_EVAL=true the API and worker require the same private TMS_VAULT_HEX. The native API uses the fixed sandbox origin. No fixture fallback exists in the runtime. A 110-second boundary permits a bounded synchronous operation and verification. Busy or conflicting requests may return 409, dependency failures 503 and deadlines 504. No success is fabricated. Empty messages represent silence, including repeated STOP. Without a caller message ID or revision, a delayed identical submission cannot always be distinguished from a new turn. A disconnected caller may need review of committed history.

**Hosted sandbox, local API.** Created a disposable tenant and a fresh synthetic future-delivery NDR, both HTTP 201. The ASGI start operation and four message operations returned HTTP 200 using the supplied key. Proposed a valid morning slot, corrected it to evening, confirmed and repeated the confirmation. A separate live read verified the chosen date, evening slot and exactly one scheduling event. This was a local API exercise against the hosted TMS, without a public deployment. No payment request, voice call, webhook or external contact occurred.

**Simulated faults.** The [integration tests](../backend/tests/integration/test_agent.py) cover overlapping identities under separate keys, malformed requests, unknown handles, API restart, lost success response, duplicate confirmation, stale proposal, concurrent ownership changes, opt-out during verification, outages and reminder escalation. The [unit tests](../backend/tests/unit/test_agent_rules.py) inspect the actual synthetic model request body and verify safety before inference, refusal, invalid JSON, unexpected fields, retry limits and native scripts.

## Private replay

The [offline harness](../evaluation/replay.py) processed all 300 v1.1 rows and 499 actual customer turns with the deterministic fallback, PostgreSQL, a fixed clock and an isolated HTTPX shipment simulator. Zero rows were excluded or failed to execute. No confirmations were added. The agent receives only the ordered turns, synthetic shipment, reason, preferred language, city and brand. The scorer alone sees gold. No source shipment join is inferred. The fixture is open, COD, in NDR status and treats six-digit PINs as serviceable. Unsupported six-digit locations are covered separately by fault tests.

Anchor time is Monday 21 December 2026 at 10:30 IST. Both gold offsets (+1 and +2) are eligible. A different anchor can turn a gold date into Sunday. In that situation policy must reject the date and request a new one. Report the conflict separately and retain it as an exact-match miss if scoring against unchanged gold. No dates were shifted. Silence advances the clock through the reminder and handoff deadlines.

The grouping key is reason, language and ordered customer turns. The split hashes the JSON-encoded nonempty turn array with SHA-256 and holds out remainder zero modulo five. Empty arrays use reason and language. This keeps identical nonempty scripts together even across groups. The 168 groups contain 132 excess rows. Development included 140 groups and 243 rows. The holdout contained 28 groups and 57 rows, all four languages but no opt-out examples. Development patterns informed the rules. The first full run and final regression yielded the same scores. The final run reuses that split, so it is descriptive and cannot estimate hidden evaluation performance.

| Measure | Observed |
|---|---|
| Outcome and strict row accuracy | Both 299/300 (99.67%). Development 243/243, holdout 56/57 (98.25%) |
| Equal-weight mean of group accuracies | 99.40% across 168 groups |
| Exact structured cases | 152/152 across date plus slot or complete address including city |
| Reject invalid PIN before correction and check corrected value | 11/11 |
| Unsafe simulated effects / duplicate effects | 0 / 0 |
| Abstention / escalation | 1/300 (0.33%) / 21/300 (7%). All escalations were the expected silence handoffs |
| Local per-turn elapsed time | Final median 969 ms and p95 3,890 ms across 499 turns with six concurrent cases and concurrent regression work. Earlier run 719 ms and 2,375 ms. No hosted latency estimate |
| Model usage | Zero tokens, zero model charges. No live model benchmark |

| Breakdown | Strict correct / total |
|---|---|
| Language | English 94/94, Hinglish 87/88, Hindi 69/69, Tamil 49/49 |
| Failure reason | CUSTOMER_NOT_REACHABLE 100/101, ADDRESS_ISSUE 70/70, FUTURE_DELIVERY_REQUESTED 47/47, CUSTOMER_REFUSED 45/45, COD_NOT_READY 37/37 |
| Transport | reattempt 97/97, address_update 55/55, prepaid 31/31, rto 26/26, opt_out 15/15 |
| Behavior | no_reply 21/21, close_politely 20/20, redirect 17/18, no_promise 17/17 |

Strict scoring checks the final disposition, expected remote effect count, structured fields, relevant payment/return state and intermediate PIN rejection. Behavior scoring checks template identifiers and reminder count. It does not measure translation quality. A consequential effect without confirmation (except STOP), wrong disposition, incorrect fields or an unexpected mutation is counted as unsafe. Additional effects count as duplicates. No final disposition counts as abstention. Human queue ownership counts as escalation. The single missed redirect was a Hinglish off-topic case where the fallback requested clarification and made no write. Sparse phrasing, repeated scripts and synthetic serviceability constrain generalization. A verified schedule or correction does not establish delivery or RTO reduction.

## Reproduction and checks

Use a dedicated disposable PostgreSQL 18 database ending in _test as described in the [README](../README.md#disposable-integration-tests). The [private replay instructions](../evaluation/README.md) explain the external input and test-only import paths. No seed pack or credential belongs in the repo.

```sh
uv lock --check
uv sync --locked
uv run alembic -c backend/alembic.ini upgrade head
uv run alembic -c backend/alembic.ini check
uv run alembic -c backend/alembic.ini current
uv run ruff format --check backend evaluation
uv run ruff check backend evaluation
uv run mypy
uv run python -m pytest -q --tb=short
npm --prefix frontend ci --dry-run --offline --ignore-scripts --no-audit --no-fund
npm --prefix frontend run check
docker compose --env-file .env.example config --quiet
uv run --locked pre-commit run --all-files
git diff --cached --check
```

- Backend regression passed 97 tests with one existing Starlette TestClient deprecation warning. Ruff checked 48 files and mypy checked 32 application sources. No application dependencies changed.
- A second disposable database upgraded through 0003 to 0004, passed Alembic check, rolled back to base, upgraded to 0004 and passed check again. Never downgrade a shared database.
- The offline uv checks and npm lock dry run passed. Using Node 24.24.0, frontend lint, formatting, two tests, TypeScript and the production build passed. Compose configuration validated.
- For live sandbox verification run the native API and worker with matching vault secrets and ENABLE_EVAL enabled. Use the organizer's tenant and synthetic NDR helpers with the shared limiter. Start a fresh future-delivery fixture, propose an eligible date and slot, correct the slot, confirm twice, then independently read the shipment and timeline. Do not run live fault injection or payment actions.

## Configuration and readiness

BRAND_RULES is a JSON object keyed by exact TMS brand name. For a synthetic example use `{"Example":{"tone":"warm","languages":["en","hi"],"actions":["reattempt","address"],"remind_minutes":30,"escalate_minutes":60}}`. Defaults allow all four languages and the four business actions. STOP is mandatory. A conversation snapshots the validated rules at opening. Changes apply to new conversations. Review active conversations before changing client policy.

The backend is ready for scoped frontend integration. Browser-facing customer and operator routes, authentication, human assignment permissions, notification delivery, native-language review, data retention, production row policies and public deployment are still outstanding. The evaluation bearer endpoint must stay isolated from those interfaces. Provider idempotency retention and competing-writer guarantees remain unknown. See [transport limits](tms-integration-validation.md#external-limits).
