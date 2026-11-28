"""Provider interface. Every cloud backend implements CostProvider.

Providers are synchronous (most cloud SDKs are); the server runs them in a
worker thread with a timeout.
"""

from __future__ import annotations

from datetime import date
from typing import Literal, Protocol

from pydantic import BaseModel

GroupBy = Literal["service", "account", "region", "team"]


class CostRow(BaseModel):
    key: str
    cost: float


class DailyCost(BaseModel):
    day: date
    cost: float


class TagGap(BaseModel):
    resource_id: str
    service: str
    account: str
    region: str
    missing_tags: list[str]
    cost_in_period: float | None = None


class RightsizingCandidate(BaseModel):
    resource_id: str
    resource_type: str
    account: str
    region: str
    avg_cpu_pct: float
    max_cpu_pct: float
    monthly_cost: float | None
    suggestion: str


class CostProvider(Protocol):
    name: str

    def cost_by(self, start: date, end: date, group_by: GroupBy) -> list[CostRow]:
        """Total cost per group for [start, end)."""

    def daily_costs(self, start: date, end: date, service: str | None) -> list[DailyCost]:
        """Daily cost for [start, end), optionally for one service."""

    def tag_gaps(self, start: date, end: date, required_tags: list[str]) -> list[TagGap]:
        """Resources missing one or more required tags."""

    def rightsizing(self, max_avg_cpu_pct: float) -> list[RightsizingCandidate]:
        """Return compute resources with average CPU at or below the threshold."""
