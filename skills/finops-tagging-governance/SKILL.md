---
name: finops-tagging-governance
description: Design tagging, cost allocation, showback/chargeback, budgets, and anomaly-alert policies for cloud environments. Use whenever the user asks about tagging standards, untagged resources, cost allocation, shared cost splitting, budgets, alerts, or FinOps governance.
---
# FinOps Tagging and Governance

## Workflow
1. Ask: number of teams, environments, cloud(s), and existing tags (only if not given).
2. Propose a minimal mandatory tag set (5 max): owner, team/cost-center, environment, application, and one of data-classification or project.
3. Define naming/value rules and allowed values.
4. Provide enforcement: policy-as-code idea (AWS SCP/Tag Policies, Azure Policy, GCP Org Policy), CI checks, and a weekly untagged report.
5. Define handling for untagged and shared costs (proportional split, even split, or fixed driver).
6. Draft budgets and alerts: thresholds at 50/80/100% and anomaly rules by account/team.
7. Give a 30/60/90 day rollout plan.

## Rules
- Keep it simple: fewer tags with high compliance beat many tags with low compliance.
- Write policies a team can follow, not only a table for auditors.
