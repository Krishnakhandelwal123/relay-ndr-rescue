# ADR 007 — Browser inbox and managed HTTPS deployment

Status — Proposed for review

## Decision and rationale

Serve one React build with the API, use bounded query refresh and a managed identity provider. Keep chat acceptance durable in PostgreSQL. This avoids a paid messaging integration and a second frontend server.

## Assumptions, alternatives and failure modes

Assumes an always-on plan, private database access, suitable identity provider and log controls. Browser inbox acceptance cannot prove human reach. Polling adds database reads. Real channel delivery needs separate consent and evidence.

## Verification

T02, T13 and T14 measure refresh, persistence, login, cohort accuracy and recovery. Switch to push updates only if the measured lag or query load requires it.
