# ADR 004 — Mandatory polling with shared quota

Status — Proposed for review

## Decision and rationale

Use resumable NDR polling, persistent event uniqueness and one shared rolling budget per key. Reserve capacity for both interactive actions and recovery. The feed must be sufficient for safe openings.

## Assumptions, alternatives and failure modes

Offset pagination can miss moving records. Webhook-only intake can drop events. A per-process limiter overspends and a detail request per shipment misses the burst deadline.

## Verification

T04 and T05 measure page completeness, lag, throughput and fairness. If the feed is insufficient, request upstream changes and report infeasibility.
