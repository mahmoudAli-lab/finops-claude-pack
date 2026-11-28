---
name: finops-commitment-planner
description: Plan cloud commitments (Savings Plans, Reserved Instances, committed use discounts) from steady-state usage, with break-even and risk analysis. Use whenever the user asks about reserved instances, savings plans, CUDs, commitment coverage, utilization of commitments, or 1-year vs 3-year decisions.
---
# FinOps Commitment Planner

## Workflow
1. Establish the stable baseline: lowest consistent hourly/daily usage over 3+ months, by family/region.
2. Check what commitments already exist and their coverage/utilization.
3. Compare options: on-demand, flexible plan, specific reservation, 1-year vs 3-year, payment type.
4. Show a scenario table: commit level 60/70/80% of baseline, with saving, break-even month, and downside if usage drops 20% and 40%.
5. Recommend a staged purchase (e.g., commit in tranches) with review dates.
6. Note exit options: resale, convert, expiry timing.

## Rules
- All discount rates and prices are placeholders unless provided by the user: label "verify on pricing page / account team".
- Never recommend committing to usage that is trending down or being migrated.
- Show assumptions explicitly in a short list.
