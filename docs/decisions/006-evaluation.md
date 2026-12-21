# ADR 006 — Separate synchronous evaluator boundary

Status — Proposed for review

## Decision and rationale

Expose exactly two flag-gated operations for sandbox keys. Use a scoped opaque handle, persist turn progress and await write-back before returning success.

## Assumptions, alternatives and failure modes

The interface supplies no caller message ID. Identical turns may be legitimate. Text-only deduplication loses intent. Async polling would change the mandatory contract. Hard timeouts can require an error and later reconciliation.

## Verification

T03, T06 and T15 test key isolation, response timing, retries and crashes. Clarify timeout and error handling with the organizer.
