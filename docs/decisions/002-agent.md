# ADR 002 — Model interpretation with deterministic authority

Status — Proposed for review

## Decision and rationale

The same words can mean different things after a booking summary or a return question. Give a replaceable structured-output model only redacted context. Use local state, field validation and consent to authorize actions.

## Assumptions, alternatives and failure modes

Assumes reviewed templates and adequate local extraction. More clarification is preferable to an invented commitment. Regex alone is brittle across languages. Autonomous tools and retrieval add risk without a knowledge-retrieval requirement.

## Verification

Compare the deterministic baseline and candidate models in T07–T10, T15–T17. Block deployment on unauthorized action, leakage or unsupported promises.
