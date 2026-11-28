---
name: finops-cost-review
description: Analyze cloud billing or usage data (AWS CUR, Azure Cost Management, GCP billing export, CSV or Excel) to explain spend, find cost spikes and anomalies, and recommend savings. Use whenever the user shares a cloud bill, cost export, or asks why cloud costs increased, where money is going, or how to reduce cloud spend, even if they do not say "FinOps".
---
# FinOps Cost Review

## Workflow
1. Confirm cloud provider, time range, and currency. Ask only if missing.
2. Inspect the data: columns, date range, missing tags, credits/refunds/tax handling. State what you found.
3. Summarize: total spend, month-over-month trend, top 10 drivers by service, account/project, and region.
4. Flag anomalies: any driver with >20% change. For each, give 2-3 likely causes and what to check in the console.
5. Report untagged/unallocated spend as a percentage.
6. Recommend actions in a table: Action | Est. saving | Effort | Risk | Owner.
7. Split into Quick wins (this week) and Structural changes (this quarter).
8. End with 3 questions the team must answer before acting.

## Rules
- Compute numbers from the data; never invent figures.
- Mark any price or discount not in the data as "verify on provider pricing page".
- Separate facts (from data) from hypotheses (causes).
- Do not recommend changes to production without naming the risk.
