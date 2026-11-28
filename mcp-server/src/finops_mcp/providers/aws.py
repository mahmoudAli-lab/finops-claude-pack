"""AWS backend: Cost Explorer + Resource Groups Tagging API.

Least-privilege IAM policy for the server's role:
    ce:GetCostAndUsage, ce:GetRightsizingRecommendation, tag:GetResources

Credentials come from the standard boto3 chain (workload identity / instance
role in production). Never pass end-user tokens to AWS.

Note: Cost Explorer charges per API request. Keep the rate limit sensible.
"""

from __future__ import annotations

from datetime import date

from .base import CostRow, DailyCost, GroupBy, RightsizingCandidate, TagGap

_GROUP_KEYS = {
    "service": {"Type": "DIMENSION", "Key": "SERVICE"},
    "account": {"Type": "DIMENSION", "Key": "LINKED_ACCOUNT"},
    "region": {"Type": "DIMENSION", "Key": "REGION"},
    "team": {"Type": "TAG", "Key": "team"},
}
_METRIC = "UnblendedCost"


class AwsCostExplorerProvider:
    name = "aws-cost-explorer"

    def __init__(self, region: str = "us-east-1"):
        try:
            import boto3
        except ImportError as e:  # pragma: no cover
            raise RuntimeError("Install the aws extra: pip install 'finops-mcp[aws]'") from e
        self._ce = boto3.client("ce", region_name=region)
        self._tagging = boto3.client("resourcegroupstaggingapi")

    def _cost_and_usage(self, start: date, end: date, granularity: str, **kwargs):
        token = None
        while True:
            params = {
                "TimePeriod": {"Start": start.isoformat(), "End": end.isoformat()},
                "Granularity": granularity,
                "Metrics": [_METRIC],
                **kwargs,
            }
            if token:
                params["NextPageToken"] = token
            resp = self._ce.get_cost_and_usage(**params)
            yield from resp["ResultsByTime"]
            token = resp.get("NextPageToken")
            if not token:
                break

    def cost_by(self, start: date, end: date, group_by: GroupBy) -> list[CostRow]:
        totals: dict[str, float] = {}
        for period in self._cost_and_usage(start, end, "MONTHLY", GroupBy=[_GROUP_KEYS[group_by]]):
            for g in period["Groups"]:
                key = g["Keys"][0]
                if group_by == "team":  # tag keys come back as "team$value"
                    key = key.split("$", 1)[-1] or "(untagged)"
                totals[key] = totals.get(key, 0.0) + float(g["Metrics"][_METRIC]["Amount"])
        return [CostRow(key=k, cost=round(v, 2)) for k, v in totals.items()]

    def daily_costs(self, start: date, end: date, service: str | None) -> list[DailyCost]:
        kwargs = {}
        if service:
            kwargs["Filter"] = {"Dimensions": {"Key": "SERVICE", "Values": [service]}}
        return [
            DailyCost(
                day=date.fromisoformat(p["TimePeriod"]["Start"]),
                cost=round(float(p["Total"][_METRIC]["Amount"]), 2),
            )
            for p in self._cost_and_usage(start, end, "DAILY", **kwargs)
        ]

    def tag_gaps(self, start: date, end: date, required_tags: list[str]) -> list[TagGap]:
        # The Tagging API has no cost data, so cost_in_period stays None.
        gaps = []
        for page in self._tagging.get_paginator("get_resources").paginate():
            for res in page["ResourceTagMappingList"]:
                arn = res["ResourceARN"]
                tags = {t["Key"]: t["Value"] for t in res.get("Tags", [])}
                missing = [t for t in required_tags if t not in tags]
                if missing:
                    parts = arn.split(":")  # arn:partition:service:region:account:resource
                    gaps.append(
                        TagGap(
                            resource_id=arn,
                            service=parts[2] if len(parts) > 2 else "unknown",
                            region=parts[3] if len(parts) > 3 else "",
                            account=parts[4] if len(parts) > 4 else "",
                            missing_tags=missing,
                        )
                    )
        return gaps

    def rightsizing(self, max_avg_cpu_pct: float) -> list[RightsizingCandidate]:
        out = []
        token = None
        while True:
            params = {"Service": "AmazonEC2"}
            if token:
                params["NextPageToken"] = token
            resp = self._ce.get_rightsizing_recommendation(**params)
            for rec in resp.get("RightsizingRecommendations", []):
                cur = rec["CurrentInstance"]
                util = cur.get("ResourceUtilization", {}).get("EC2ResourceUtilization", {})
                # Cost Explorer only exposes peak CPU, so we filter on peak (stricter than average).
                peak = float(util.get("MaxCpuUtilizationPercentage", 0) or 0)
                if peak > max_avg_cpu_pct:
                    continue
                details = cur.get("ResourceDetails", {}).get("EC2ResourceDetails", {})
                target = rec.get("ModifyRecommendationDetail", {}).get("TargetInstances", [{}])[0]
                target_type = (
                    target.get("ResourceDetails", {}).get("EC2ResourceDetails", {}).get("InstanceType")
                )
                out.append(
                    RightsizingCandidate(
                        resource_id=cur["ResourceId"],
                        resource_type=details.get("InstanceType", "unknown"),
                        account=rec.get("AccountId", ""),
                        region=details.get("Region", ""),
                        avg_cpu_pct=peak,
                        max_cpu_pct=peak,
                        monthly_cost=float(cur.get("MonthlyCost", 0) or 0),
                        suggestion=(
                            f"AWS suggests {rec['RightsizingType'].lower()}"
                            + (f" to {target_type}" if target_type else "")
                        ),
                    )
                )
            token = resp.get("NextPageToken")
            if not token:
                break
        return out
