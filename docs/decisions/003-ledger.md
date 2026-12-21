# ADR 003 — Persist immutable intent before dispatch

Status — Proposed for review

## Decision and rationale

Store one canonical payload and key per authorized revision. Reconcile ambiguous commits by comparing current state and timeline with the preflight baseline. This preserves evidence across lost responses.

## Assumptions, alternatives and failure modes

Remote retention and correlation are unknown. A blind retry risks duplicate courier work. A local transaction cannot atomically commit remote state. Some outcomes require staff review even after a successful remote write.

## Verification

T06 and T12 cover dropped responses, constrained replays, expired keys and delayed visibility. Revisit automated replay only after provider evidence.
