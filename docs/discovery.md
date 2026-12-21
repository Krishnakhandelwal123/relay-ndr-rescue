# Relay — Dellivery NDR Rescue

## Why the desk needs earlier contact

Dellivery’s 40-person non-delivery report (NDR) desk in Gurugram calls customers from a spreadsheet. It reaches about 35%, often after the courier has marked a shipment for return. About 18% of cash-on-delivery orders fail on the first attempt. Each return to origin (RTO) costs the brand INR 150–200 in freight. Operations reports losing brands over high returns. Duplicate bookings also penalize couriers.

Today the desk asks for corrected details, offers another delivery attempt or prepaid payment, and marks persistent order denials for return. Staff end abusive exchanges politely. The exact transfer from spreadsheet to dispatch remains unverified.

## Five-day pilot

1. Poll the transport management system (TMS) because webhooks can drop events. Check shipment status and suppression. Initiate WhatsApp-style web chat within **30 minutes of the failed attempt** for every eligible customer.
2. Address the reported failure in English, Hinglish, Hindi or Tamil. Offer language choice when unknown. In the seed, 613 of 2,000 preferences are null. Follow the language of the reply.
3. Confirm a morning, afternoon or evening slot from today through three days ahead in IST, excluding Sundays. For address corrections, collect house number, landmark, city and pincode and verify serviceability before writing. For a prepaid switch, the TMS sends the payment link.
4. Clarify denial once without arguing. Confirm a return for persistent denial or final refusal. End abuse politely without changing the shipment. After silence, send one reminder then hand off to the desk. STOP suppresses future outreach immediately and requires TMS opt-out.
5. Verify each authorized change once so dispatch sees the right instruction. Give the desk a live filtered list, conversation history, shipment timeline and human takeover. Show ops and finance outcomes and cost.

## Four-week targets and week-one review

- Reduce pilot-brand RTO from **31% to below 24%**. Exceed **70%** successful re-attempts. Keep median resolution **under two hours**.
- Review outreach latency, actual replies, unresolved age, incorrect actions and opt-outs daily by reason and language. Separate verified deliveries after intervention from bookings. Explain cost **above INR 10 per rescue** to finance.
- Agree on the baseline denominator and final delivery evidence before claiming improvement. [Measurement rules](requirements.md#measurement-rules) distinguish targets from proposed calculations.

## Boundaries and risks

Protect customer data in prompts and logs. Never promise refunds, discounts or free delivery. If a write response disappears, verify the outcome before risking another booking. Pause affected automation on errors or suppression breaches.

Prioritize reliable write-back, safety, both evaluator hooks and a deployed demo. Defer voice, production messaging, payment collection, refund decisions, routing and fleet-wide rollout. The five-day demo cannot establish four-week impact.

Sources include the v1.1 client brief, kickoff transcript and [dataset audit](dataset-analysis.md). See the [risk register](assumptions-and-risks.md) for unresolved decisions.
