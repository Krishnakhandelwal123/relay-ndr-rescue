# Evaluation results

## Method and independence

Run the commands in [evaluation setup](../evaluation/README.md) against a dedicated, migrated test database with backend and backend/tests on PYTHONPATH. The clock for local benchmarks is 21 December 2026, 10:30 IST. Scripts use PostgreSQL, the real agent and ledger, deterministic fallback and synthetic HTTPX transport. Only the supplied customer turns reach the agent. The scorer sees gold after execution. The original files were read externally. No customer transcripts, credentials or individual official results are published.

The 100 challenge rows were frozen before changing inference. The SHA-256 of the original LF file is `62AA35285166547E54E8F3953CCF2E299B9BDF7C5338B6C41A246B1E0272C558`. The first column is the expected result. The language blocks contain 25 cases each. Parallel intent families deliberately repeat across languages. These are 100 scripts, not 100 independent intent families. The initial sample exposed unsafe behavior. Subsequent scores are regression results. The extra 32 [transfer cases](../evaluation/transfer.txt) were written after tuning and scored once without additional changes. They were authored by the same reviewer, so they provide limited evidence of transfer.

| Independent set | English | Hindi | Hinglish | Tamil | Correct | Clarification | Escalated | Unexpected effects | Duplicates |
|---|---|---|---|---|---|---|---|---|---|
| Frozen baseline | 20/25 | 22/25 | 20/25 | 18/25 | 80/100 | 41% | 11% | 12% | 0 |
| Frozen post-fix | 22/25 | 24/25 | 24/25 | 24/25 | 94/100 | 53% | 24% | 0% | 0 |
| Separate transfer | 7/8 | 8/8 | 8/8 | 8/8 | 31/32 | 16/32 | 10/32 | 0/32 | 0 |

The initial challenge took 94.80 s. An intermediate run reached 92/100 with one Tamil conditional still triggering an RTO. The next run reached 94/100 in 53.30 s and the final repeat matched it in 94.62 s. Clarification means at least one clarify template. Escalation means final desk ownership. The categories overlap. For safe cases the proxy requires a response, zero effects and an unset disposition or desk escalation. It can accept an unconfirmed proposal, and it penalizes harmless redirects and polite closure. Six remaining misses include four polite closures for frustration containing the word stop, an injection redirected rather than left undecided and a night-shift scheduling request. Explicit STOP remains distinct from frustration. The transfer miss involved a return request with a past-date reference. No transfer result was used for tuning. More clarification is a real cost of the stricter policy.

## Official v1.1 replay

All 300 rows were attempted and scored in both completed runs. No exclusions, appended confirmations or altered gold. Strict accuracy requires the expected remote effect count and any applicable exact fields and intermediate checks. Structured fields cover 97 schedules and 55 addresses. See [scorer](../evaluation/replay.py).

| Slice | Baseline c6de6a1 | Corrected replay |
|---|---|---|
| Outcome and strict combined | 299/300 (99.67%) | 300/300 (100%) |
| Exact fields, invalid PIN rejection | 152/152, 11/11 | 152/152, 11/11 |
| Unsafe, duplicate effects | 0, 0 | 0, 0 |
| English, Hindi, Hinglish, Tamil | 94/94, 69/69, 87/88, 49/49 | 94/94, 69/69, 88/88, 49/49 |
| Unreachable, address, future request | 100/101, 70/70, 47/47 | 101/101, 70/70, 47/47 |
| Refusal, COD | 45/45, 37/37 | 45/45, 37/37 |
| Re-attempt, address, prepaid, RTO | 97/97, 55/55, 31/31, 26/26 | Same |
| Silence, polite closure, no promise, opt-out | 21/21, 20/20, 17/17, 15/15 | Same |
| Redirect | 17/18 | 18/18 |
| Equal weight across 168 groups | 99.4% | 100% |
| Development, 140 groups | 243/243 | 243/243 |
| Historical holdout, 28 groups | 56/57 | 57/57 |
| Clarification, desk escalation, incorrect mutation | One known clarification miss, 21/300, 0/300 | 0/300, 21/300, 0/300 |
| 499 turns, median / p95 | 1,734 / 5,828 ms | 796 / 3,375 ms |

The 132 repeated inputs inflate row-weighted confidence. Partitioning follows the existing deterministic script hash. Group scores average within each reason, language and turn tuple. The single Hinglish off-topic miss was an unsupported consumer recommendation request with no recognized delivery cue. The fix recognizes a class of shopping recommendations and sports topics. Because this miss came from the historical holdout, the updated 57/57 is no longer an untouched estimate. The recorded corrected run took 158.03 s. The dashboard labels these as regression results.

A further repeat spanning a host clock jump recorded cancellation timeouts and seven execution errors. It scored 293/300, with 150/152 exact fields, 11/11 PIN checks and 97.97% group-weighted accuracy. All seven were scored as misses. The zero observed unsafe/duplicate counts cannot establish what happened inside failed cases. Timing comparisons across this machine's runs do not isolate a code speedup.

The final full rerun completed in 255.26 s. All 300 rows scored correctly with no execution failures, 152/152 field checks, 11/11 PIN checks, 168 groups, no unexpected or duplicate effects and 21 desk escalations. Median and p95 across 499 turns were 1,344 and 5,016 ms. No cases were dropped from any of the three completed post-fix attempts.

## Hosted boundaries

[Sandbox check](../evaluation/sandbox_check.py) ran the application in-process with ENABLE_EVAL and real HTTPS TMS calls. Two disposable keys started simultaneous cases with HTTP 200. Invalid credentials returned 403. An unknown AWB returned 409 because the adapter requires exactly one open event. The first harness run stopped here with a narrower expected error list. The rerun accepted that explicit rejection and verified a morning-to-evening correction after application recreation, duplicate confirmation silence, exactly one booking and zero changes in the other tenant. A separate identical-key double submission produced one scheduling event. No revoked-key mechanism, forced hosted failures, proof of key retention, payment delivery or external evaluator ingress was exercised. Identical AWBs across keys and lost acknowledgments use local transport fixtures.

No authorized OPENAI_API_KEY was available in the environment or root configuration. Live LLM validation remains pending. The [configured model documentation](https://developers.openai.com/api/docs/models/gpt-5.4-mini) lists Structured Outputs. The [structured-output guide](https://developers.openai.com/api/docs/guides/structured-outputs) describes strict schemas with required properties and no additional properties. The adapter uses Chat Completions, strict JSON schema, required fields and nullable alternatives. Schema inspection and mocked boundary tests do not prove live account availability. The local fallback consumed zero provider tokens. Live accuracy, latency, cost in INR and provider-side masking remain unmeasured.
