---
name: finops-rightsizing
description: Review compute, database, and storage utilization data to find oversized, idle, or wasteful resources and propose safe rightsizing. Use whenever the user shares CPU/memory metrics, instance lists, utilization reports, or asks about reducing VM, database, or storage cost, even if they do not say "rightsizing".
---
# FinOps Rightsizing

## Workflow
1. Identify resource types, the metric window (need at least 14 days; prefer 30), and peak vs average values.
2. Classify each resource: Idle, Oversized, Right-sized, Undersized/at risk.
3. For oversized ones, propose a target size/family and estimate saving. Say "verify price".
4. Check blockers: memory vs CPU bound, burst patterns, licensing, EBS/network limits, autoscaling, reserved commitments already bought.
5. Output a table: Resource | Current | Observed p95 | Proposed | Saving | Risk | Rollback.
6. Add a rollout plan: non-prod first, one change at a time, monitor window, rollback trigger.
7. List also non-compute waste: unattached volumes, old snapshots, idle load balancers, unused IPs.

## Rules
- Use p95/p99, not only averages.
- Never downsize on CPU alone if memory metrics are missing: say so.
- Flag anything stateful or customer-facing as higher risk.
