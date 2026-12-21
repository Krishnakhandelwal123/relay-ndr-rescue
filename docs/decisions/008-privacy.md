# ADR 008 — Minimize data and isolate tenants

Status — Proposed for review

## Decision and rationale

Use server-side scopes, forced row policies, managed keys, local redaction and allowlisted telemetry. Publish only synthetic cases and aggregates.

## Assumptions, alternatives and failure modes

Identity, secret and backup controls depend on the eventual host. Masking can miss multilingual free text. Block uncertain egress even if model coverage falls. Direct model access to raw chat is excluded.

## Verification

T15 and T16 exercise cross-tenant references, canaries and log surfaces. Pause affected services on leakage.
