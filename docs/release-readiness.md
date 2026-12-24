# Release decision

**Release candidate ready for controlled hosting. Public evaluation remains blocked.** See the [new validation record](deployment-validation.md), [deployment guide](deployment-guide.md) and [operations runbook](operations-runbook.md). Local HTTPS exercised the official sandbox. Personal OCI access, confirmed free capacity, DNS and external smoke are outstanding. No paid service, live LLM or voice call was used. The scorecard records baseline coverage with updated publication, CI and pincode evidence.

## Release scorecard

All 38 IDs follow [the source matrix](requirements.md). Pass means observed within the named scope. Partial and pending retain unmet acceptance conditions. Paths are relative to backend/relay or frontend/src. Test keys refer to [transport](../backend/tests/integration/test_transport.py) (T), [agent](../backend/tests/integration/test_agent.py) (A), [web](../backend/tests/integration/test_web.py) (W), [browser](../evaluation/browser.cjs) (B), [private replay](../evaluation/replay.py) (R), [load](../evaluation/load_check.py) (L) and [official sandbox](../evaluation/sandbox_check.py) (H). H denotes official sandbox evidence. See the release validation record for later HTTPS and CI checks. No competition points are asserted.

| ID | Status | Implementation and checks | Demonstration and remaining condition |
|---|---|---|---|
| C1 | Partial | worker.py, api/desk.py, L | Open overdue queue. Actual receipt and historical late openings need channel evidence. |
| C2 | Pending | Overview.tsx, L | Open definitions. Four-week RTO, retry and duration targets need field outcomes. |
| C3 | Partial | application/ledger.py, H | Read corrected evening slot and event. Courier dispatch visibility unknown. |
| M1.1 | Reviewed | [Discovery](discovery.md), manual | Show scope, risks and pilot metrics. Print pagination depends on renderer. |
| E1 | Pass | [GitHub metadata](deployment-validation.md) | Public creation on 24 December after the 21 December unlock. Anonymous access verified. |
| E2 | Pass | api/evaluation.py, A/H | Start with two keys. Health-only default keeps both routes absent when disabled. |
| E3 | Partial | api/evaluation.py, A/H/R | Correct a slot, confirm, inspect one effect. Four-language coverage uses local transport. |
| E4 | Partial | README, Compose, B | Hosted CI passed. Public HTTPS still requires personal hosting and external checks. |
| E5 | Partial | Walkthrough below, manual | Rehearse with ops and record questions. |
| M2.1 | Pass locally | application/ingestion.py, T/L | Resume failed page and rescan 2,000. Remote paging under churn unknown. |
| M2.2 | Pass locally | persistence/quota.py, T | Show 10 background plus 20 interactive permits. No hosted saturation. |
| M2.3 | Pass locally | integrations/tms.py, T | Inject 500, 503, timeout and Retry-After. Test sleep shortened. |
| M2.4 | Pass in scope | application/ledger.py, T/H | Replay same booking key, one timeline event. Key retention unknown. |
| M4.1 | Partial | application/ledger.py, T/A/H | Inspect booking and other action fixtures. Hosted payment excluded. |
| M4.2 | Partial | persistence/transport.py, Cases.tsx, T/B | Inspect action, replies and timeline. No complete carrier event replication. |
| M4.3 | Pass locally | application/ledger.py, T/B | Open manual review and read evidence. Ambiguity stays on hold. |
| S1 | Pass locally | application/agent.py, A/T | Race takeover with dispatch. In-flight remote changes cannot be undone locally. |
| M3.1 | Pass locally | intelligence/phrases.py, R | Filter all five reasons and inspect openings. |
| M3.2 | Partial | intelligence/extract.py, R/B | Switch language and inspect native responses. Fluent sign-off pending. |
| M3.3 | Pass in scope | policy/transport.py, A/H | Confirm today through +3 excluding Sunday. No capacity feed. |
| M3.4 | Pass locally | application/dialogue.py, A/R | Correct an invalid PIN and test landmark-only merge. |
| M3.5 | Pass locally | application/dialogue.py, A/B | Confirm prepaid. Payment link is TMS-owned. |
| M3.6 | Pass in scope | application/agent.py, A/H | Revise then confirm. Delayed identical texts have no caller revision in evaluator. |
| M3.7 | Pass locally | worker.py, A/L | Advance clock past both deadlines. One reminder then desk. |
| M3.8 | Pass locally | application/dialogue.py, A/R | Test persistent denial, ordinary refusal and abuse. Dialect limits remain. |
| M6.1 | Partial | intelligence/provider.py, unit tests, A | Inspect typed cues and canary logs. No live provider or edge log verification. |
| M6.2 | Pass locally | intelligence/extract.py, R | Ask for discounts and refunds. No concession path. |
| M6.3 | Pass locally | application/agent.py, A/W | STOP across owner changes and outages. Suppression scope depends on identity matching. |
| S2 | Pass in scope | api/access.py, api/evaluation.py, A/W/H | Compare overlapping synthetic AWBs and distinct hosted tenants. Handles are bearer capabilities. |
| M5.1 | Pass locally | Cases.tsx, B/L | Filter and page. Background tab polling depends on browser. |
| M5.2 | Pass locally | Cases.tsx, B/W | Claim, send approved reply, resume AI, verify STOP. |
| M5.3 | Partial | Overview.tsx, W/L | Reconcile definitions with opening and action counts. Terminal metrics unavailable. |
| G1.1 | Pass locally | evaluation/replay.py, R | Review aggregate tables and split leakage note. Simulated transport. |
| G1.2 | Partial | Overview.tsx, manual model below | Demonstrate missing-data state. No actual expense ledger or alerts. |
| G2 | Pass locally | Settings.tsx, api/desk.py, A/W/B | Save policy as lead. Applies to new chats only. |
| B1 | Deferred | No voice integration | Out of scope. |
| B2 | Partial | application/dialogue.py and ledger.py, A/R | Official client returned true for 110011 and false for 000000. Verify the public path. |
| B3 | Partial | intelligence/phrases.py, B | Show Hindi and Tamil confirmation. Native review pending. |

## Business and walkthrough

Contacted is distinct customers with a recorded opening. Response uses distinct opened shipments with inbound turns divided by opened shipments. Resolved is a chat state. Verified recovery actions count confirmed address, scheduling and prepaid operations with read-back. Median and p90 measure earliest selected failure to first verified non-opt-out decision per shipment, excluding open cases. A return can resolve a conversation. Actual delivery requires a terminal feed. Apply the [cohort definitions](requirements.md) to mature shipments for rescue, RTO and re-attempt success. Missing evidence remains unavailable.

Illustration only. Suppose 100 verified incremental rescues, INR 400 channel spend, INR 200 AI and INR 300 allocated operations. Unit cost is (400 + 200 + 300) / 100 = INR 9. Gross avoided RTO at INR 150–200 each would be INR 15,000–20,000, or INR 14,100–19,100 after listed costs. Attribution requires a comparison group. Zero rescues gives undefined cost. With 100 rescues, INR 1,000 costs exactly INR 10 each. INR 1,001 costs 10.01 and triggers an explanation to operations covering volumes, message frequency, token mix and human handling.

For a wrong booking, acknowledge the impact, pause further action, read the consent revision and carrier timeline, assign a lead and request a verified correction. Tell the customer only what the carrier confirms. Review competing writers and how the proposal was interpreted. Explain deferring voice and payment collection. In week one track missing and late openings, replies, escalations, verified corrections, ambiguous writes, opt-outs, duration percentiles, duplicate effects and spend. Compare mature delivery outcomes after four weeks.
