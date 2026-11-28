"""Reads FOCUS-style CSV exports, so you can run the server on your own billing export.

costs.csv columns (a subset of the FinOps FOCUS spec):
    ChargePeriodStart, ServiceName, SubAccountId, RegionId, ResourceId, BilledCost, Tags
    Tags is a JSON object, e.g. {"team": "payments", "env": "prod"}

utilization.csv columns:
    ResourceId, ResourceType, SubAccountId, RegionId, AvgCpuPct, MaxCpuPct, MonthlyCost
"""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from .base import CostRow, DailyCost, GroupBy, RightsizingCandidate, TagGap


@dataclass(frozen=True)
class _Line:
    day: date
    service: str
    account: str
    region: str
    resource_id: str
    cost: float
    tags: dict[str, str]


class SampleCsvProvider:
    name = "sample-csv"

    def __init__(self, data_dir: Path):
        self._lines = self._load_costs(data_dir / "costs.csv")
        self._util_path = data_dir / "utilization.csv"

    @staticmethod
    def _load_costs(path: Path) -> list[_Line]:
        if not path.exists():
            raise FileNotFoundError(f"Cost export not found: {path}")
        lines = []
        with path.open(newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                raw_tags = (row.get("Tags") or "").strip()
                tags = json.loads(raw_tags) if raw_tags else {}
                lines.append(
                    _Line(
                        day=date.fromisoformat(row["ChargePeriodStart"][:10]),
                        service=row["ServiceName"],
                        account=row["SubAccountId"],
                        region=row["RegionId"],
                        resource_id=row["ResourceId"],
                        cost=float(row["BilledCost"]),
                        tags={k: str(v) for k, v in tags.items() if str(v).strip()},
                    )
                )
        return lines

    def _in_range(self, start: date, end: date):
        return (ln for ln in self._lines if start <= ln.day < end)

    def cost_by(self, start: date, end: date, group_by: GroupBy) -> list[CostRow]:
        totals: dict[str, float] = defaultdict(float)
        for ln in self._in_range(start, end):
            key = {
                "service": ln.service,
                "account": ln.account,
                "region": ln.region,
                "team": ln.tags.get("team", "(untagged)"),
            }[group_by]
            totals[key] += ln.cost
        return [CostRow(key=k, cost=round(v, 2)) for k, v in totals.items()]

    def daily_costs(self, start: date, end: date, service: str | None) -> list[DailyCost]:
        totals: dict[date, float] = defaultdict(float)
        for ln in self._in_range(start, end):
            if service is None or ln.service.lower() == service.lower():
                totals[ln.day] += ln.cost
        return [DailyCost(day=d, cost=round(c, 2)) for d, c in sorted(totals.items())]

    def tag_gaps(self, start: date, end: date, required_tags: list[str]) -> list[TagGap]:
        by_resource: dict[str, tuple[_Line, float]] = {}
        for ln in self._in_range(start, end):
            prev = by_resource.get(ln.resource_id)
            by_resource[ln.resource_id] = (ln, (prev[1] if prev else 0.0) + ln.cost)
        gaps = []
        for rid, (ln, cost) in by_resource.items():
            missing = [t for t in required_tags if t not in ln.tags]
            if missing:
                gaps.append(
                    TagGap(
                        resource_id=rid,
                        service=ln.service,
                        account=ln.account,
                        region=ln.region,
                        missing_tags=missing,
                        cost_in_period=round(cost, 2),
                    )
                )
        return gaps

    def rightsizing(self, max_avg_cpu_pct: float) -> list[RightsizingCandidate]:
        if not self._util_path.exists():
            return []
        out = []
        with self._util_path.open(newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                avg, peak = float(row["AvgCpuPct"]), float(row["MaxCpuPct"])
                if avg > max_avg_cpu_pct:
                    continue
                if peak < 20:
                    suggestion = "Downsize two sizes or consolidate; verify memory/IO before acting"
                elif peak < 50:
                    suggestion = "Downsize one size; verify memory/IO before acting"
                else:
                    suggestion = "Spiky: consider burstable or autoscaling instead of a smaller fixed size"
                out.append(
                    RightsizingCandidate(
                        resource_id=row["ResourceId"],
                        resource_type=row["ResourceType"],
                        account=row["SubAccountId"],
                        region=row["RegionId"],
                        avg_cpu_pct=avg,
                        max_cpu_pct=peak,
                        monthly_cost=float(row["MonthlyCost"]) if row.get("MonthlyCost") else None,
                        suggestion=suggestion,
                    )
                )
        return out
