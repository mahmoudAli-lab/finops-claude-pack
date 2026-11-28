# Prompt Recipes

Formula: **Role + Goal + Context + Format + Rules**

## 1. Cost spike investigator
You are a FinOps analyst. Using the attached billing export for [cloud], [period], find the top 5 cost increases by service and account, give likely causes, and what to check in the console. Output a table. Do not invent numbers.

## 2. Rightsizing review
Attached are utilization metrics for [N] instances. Classify each as idle/oversized/right-sized/at risk using p95, propose targets, estimate savings (mark prices "verify"), and give a safe rollout order.

## 3. Commitment planner
Here is 3 months of steady usage. Compare on-demand vs Savings Plan/RI for 1 and 3 years at 60/70/80% coverage. Show break-even and the downside if usage drops 20%.

## 4. Architecture cost review
Here is my architecture: [describe]. Where is it likely overspending? Give 5 changes ranked by saving vs effort, with reliability trade-offs.

## 5. Tagging standard
Draft a tagging standard for [N] teams and [N] environments with enforcement and a plan for untagged spend.

## 6. Executive report
Turn this month's data into a one-page CFO summary: headline, numbers, drivers, risks, decisions needed, next 30 days.

## 7. Unit economics
Using cost and usage [attach], calculate cost per [customer/transaction/GB] by month and explain what drives the change.
