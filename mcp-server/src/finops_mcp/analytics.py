"""Pure functions: aggregation done server-side so the model gets small, exact answers."""

from __future__ import annotations

import statistics
from datetime import date

from .providers.base import DailyCost


def percentile(values: list[float], pct: float) -> float:
    """Linear-interpolated percentile, pct in [0, 100]."""
    if not values:
        return 0.0
    s = sorted(values)
    k = (len(s) - 1) * pct / 100
    lo, hi = int(k), min(int(k) + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def pct_change(old: float, new: float) -> float | None:
    if old == 0:
        return None
    return round((new - old) / old * 100, 1)


def anomalies(series: list[DailyCost], threshold: float = 3.5) -> list[DailyCost]:
    """Days far from the median, using the robust modified z-score (MAD-based)."""
    if len(series) < 7:
        return []
    costs = [d.cost for d in series]
    med = statistics.median(costs)
    mad = statistics.median(abs(c - med) for c in costs)
    if mad == 0:
        return [d for d in series if d.cost != med]
    return [d for d in series if 0.6745 * abs(d.cost - med) / mad > threshold]


def trend(series: list[DailyCost]) -> dict:
    costs = [d.cost for d in series]
    last7, prev7 = costs[-7:], costs[-14:-7]
    peak = max(series, key=lambda d: d.cost) if series else None
    return {
        "days": len(series),
        "total": round(sum(costs), 2),
        "daily_average": round(statistics.fmean(costs), 2) if costs else 0.0,
        "last_7d_total": round(sum(last7), 2),
        "prev_7d_total": round(sum(prev7), 2),
        "week_over_week_change_pct": pct_change(sum(prev7), sum(last7)) if len(costs) >= 14 else None,
        "peak_day": peak.day.isoformat() if peak else None,
        "peak_cost": peak.cost if peak else None,
        "anomalies": [{"day": d.day.isoformat(), "cost": d.cost} for d in anomalies(series)],
    }


def weekly(series: list[DailyCost]) -> list[dict]:
    """Downsample long ranges so we don't flood the context with daily points."""
    buckets: dict[date, float] = {}
    for d in series:
        week_start = date.fromordinal(d.day.toordinal() - d.day.weekday())
        buckets[week_start] = buckets.get(week_start, 0.0) + d.cost
    return [{"week_start": k.isoformat(), "cost": round(v, 2)} for k, v in sorted(buckets.items())]


def commitment_baseline(series: list[DailyCost], levels=(0.6, 0.7, 0.8)) -> dict:
    """Stable-baseline view for commitment planning. Uses on-demand COST as a proxy for
    usage; commitment discounts are not applied here (verify on the provider pricing page)."""
    costs = [d.cost for d in series]
    n = len(costs)
    window = min(30, n // 2) or 1
    first, last = statistics.fmean(costs[:window]), statistics.fmean(costs[-window:])
    change = pct_change(first, last)
    if change is None:
        direction = "unknown"
    elif change <= -10:
        direction = "declining"
    elif change >= 10:
        direction = "growing"
    else:
        direction = "stable"
    p10 = percentile(costs, 10)
    return {
        "days_observed": n,
        "daily_min": round(min(costs), 2),
        "daily_p10": round(p10, 2),
        "daily_median": round(percentile(costs, 50), 2),
        "daily_p90": round(percentile(costs, 90), 2),
        "trend_direction": direction,
        "first_vs_last_window_change_pct": change,
        "scenarios": [
            {
                "commit_pct_of_p10_baseline": int(lvl * 100),
                "on_demand_equivalent_per_hour": round(p10 * lvl / 24, 4),
                "on_demand_equivalent_per_month": round(p10 * lvl * 30, 2),
            }
            for lvl in levels
        ],
    }
