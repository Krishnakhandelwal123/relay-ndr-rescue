# ADR 005 — Suppression and human control override automation

Status — Proposed for review

## Decision and rationale

Serialize on the customer and shipment. Use a unique assignment, fenced ownership epoch and persistent suppression. Allow a single synchronous acknowledgment for evaluation only.

## Assumptions, alternatives and failure modes

Requires trusted customer matching and an available database. A committed remote request may still land after takeover. A UI-only pause misses workers. The client must confirm permission before any real acknowledgment.

## Verification

T11, T13 and T16 force takeover and STOP before and after dispatch, across shipments and during outages. Require no future contact.
