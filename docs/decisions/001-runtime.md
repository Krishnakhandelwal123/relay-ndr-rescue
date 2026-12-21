# ADR 001 — One release with API and worker

Status — Proposed for review

## Decision and rationale

The pilot needs immediate evaluator responses and durable scheduled work. Use a FastAPI modular monolith, one shared release image, two process roles and PostgreSQL. The team can debug one transaction model in five days.

## Assumptions, alternatives and failure modes

The host must keep both processes alive. This trades independent service scaling for fewer deployments. An in-process timer could disappear on restart. Separate brokers, Kubernetes and microservices add operational work without evidence of a bottleneck.

## Verification

Kill either process during an action or reminder. Inspect recovered leases and backlogs in T02, T06 and T11. Add a broker only if measured database contention justifies it.
