"""Generate deterministic, fictional FOCUS-style sample data into ../data.

    python scripts/make_sample_data.py [--end 2026-11-28] [--days 120]

All account IDs, resource IDs and teams are fake.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import random
from datetime import date, timedelta
from pathlib import Path

ACCOUNTS = {"prod": "111122223333", "staging": "444455556666", "data": "777788889999"}

# resource_id, service, account, region, base daily cost, tags, pattern
RESOURCES = [
    ("i-0a1b2c3d4e5f60001", "Amazon EC2", "prod", "us-east-1", 120.0, {"team": "payments", "env": "prod", "cost-center": "cc-100"}, "steady"),
    ("i-0a1b2c3d4e5f60002", "Amazon EC2", "prod", "us-east-1", 95.0, {"team": "checkout", "env": "prod", "cost-center": "cc-110"}, "steady"),
    ("i-0a1b2c3d4e5f60003", "Amazon EC2", "staging", "us-west-2", 40.0, {"team": "checkout", "env": "staging"}, "steady"),
    ("i-0a1b2c3d4e5f60004", "Amazon EC2", "data", "eu-west-1", 60.0, {}, "growing"),
    ("db-PAYMENTS01", "Amazon RDS", "prod", "us-east-1", 85.0, {"team": "payments", "env": "prod", "cost-center": "cc-100"}, "steady"),
    ("db-ANALYTICS01", "Amazon RDS", "data", "eu-west-1", 55.0, {"team": "analytics", "env": "prod"}, "declining"),
    ("bucket-raw-events", "Amazon S3", "data", "eu-west-1", 30.0, {"team": "analytics", "env": "prod", "cost-center": "cc-200"}, "growing"),
    ("bucket-logs-archive", "Amazon S3", "prod", "us-east-1", 12.0, {}, "steady"),
    ("fn-image-resize", "AWS Lambda", "prod", "us-east-1", 8.0, {"team": "media", "env": "prod", "cost-center": "cc-300"}, "spike"),
    ("nat-0f1e2d3c4b5a", "Amazon VPC", "prod", "us-east-1", 22.0, {"env": "prod"}, "steady"),
    ("cluster-batch", "Amazon EKS", "data", "eu-west-1", 70.0, {"team": "analytics", "env": "prod", "cost-center": "cc-200"}, "steady"),
]

UTILIZATION = [
    ("i-0a1b2c3d4e5f60001", "m6i.4xlarge", "prod", "us-east-1", 38.0, 81.0),
    ("i-0a1b2c3d4e5f60002", "c6i.4xlarge", "prod", "us-east-1", 7.5, 18.0),
    ("i-0a1b2c3d4e5f60003", "m6i.2xlarge", "staging", "us-west-2", 3.2, 11.0),
    ("i-0a1b2c3d4e5f60004", "r6i.2xlarge", "data", "eu-west-1", 9.1, 64.0),
]


def daily_cost(base: float, pattern: str, i: int, n: int, rng: random.Random) -> float:
    weekday_factor = 0.85 if (i % 7) in (5, 6) else 1.0
    if pattern == "growing":
        base *= 1 + 0.6 * i / n
    elif pattern == "declining":
        base *= 1 - 0.5 * i / n
    elif pattern == "spike" and n - 12 <= i <= n - 10:
        base *= 9
    noise = 1 + 0.05 * math.sin(i / 3) + rng.uniform(-0.04, 0.04)
    return round(base * weekday_factor * noise, 4)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--end", default="2026-11-28", help="exclusive end date")
    ap.add_argument("--days", type=int, default=120)
    args = ap.parse_args()

    end = date.fromisoformat(args.end)
    start = end - timedelta(days=args.days)
    out = Path(__file__).resolve().parents[1] / "data"
    out.mkdir(exist_ok=True)
    rng = random.Random(42)

    with (out / "costs.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["ChargePeriodStart", "ServiceName", "SubAccountId", "RegionId", "ResourceId", "BilledCost", "Tags"])
        for i in range(args.days):
            day = start + timedelta(days=i)
            for rid, svc, acct, region, base, tags, pattern in RESOURCES:
                cost = daily_cost(base, pattern, i, args.days, rng)
                w.writerow([day.isoformat(), svc, ACCOUNTS[acct], region, rid, cost, json.dumps(tags)])

    monthly = {r[0]: r[4] * 30 for r in RESOURCES}
    with (out / "utilization.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["ResourceId", "ResourceType", "SubAccountId", "RegionId", "AvgCpuPct", "MaxCpuPct", "MonthlyCost"])
        for rid, itype, acct, region, avg, peak in UTILIZATION:
            w.writerow([rid, itype, ACCOUNTS[acct], region, avg, peak, round(monthly[rid], 2)])

    print(f"Wrote {out / 'costs.csv'} and {out / 'utilization.csv'} ({start} to {end}, exclusive)")


if __name__ == "__main__":
    main()
