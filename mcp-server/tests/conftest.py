from __future__ import annotations

from datetime import date

import pytest

from finops_mcp.config import DEFAULT_DATA_DIR, Settings
from finops_mcp.server import build_server

# Sample data covers 2026-07-31 .. 2026-11-28 (exclusive). Pin "today" so tests are stable.
TODAY = date(2026, 11, 28)


@pytest.fixture(autouse=True)
def _pin_today(monkeypatch):
    import finops_mcp.guardrails as g

    class _FixedDate(date):
        @classmethod
        def today(cls):
            return TODAY

    monkeypatch.setattr(g, "date", _FixedDate)


@pytest.fixture
def settings() -> Settings:
    return Settings(_env_file=None, data_dir=DEFAULT_DATA_DIR, rate_limit_per_minute=1000)


@pytest.fixture
def server(settings):
    return build_server(settings)
