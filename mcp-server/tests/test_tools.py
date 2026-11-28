from __future__ import annotations

import pytest
from mcp.server.fastmcp.exceptions import ToolError

from finops_mcp.config import Settings
from finops_mcp.redaction import scrub
from finops_mcp.server import build_server

EXPECTED_TOOLS = {
    "get_cost_summary",
    "get_cost_trend",
    "find_untagged_resources",
    "get_rightsizing_candidates",
    "get_commitment_baseline",
}


async def call(server, name, **args) -> dict:
    result = await server.call_tool(name, args)
    # FastMCP returns (content_blocks, structured_dict) for tools with typed output
    return result[1] if isinstance(result, tuple) else result


async def test_tool_contract_is_stable(server):
    tools = {t.name: t for t in await server.list_tools()}
    assert set(tools) == EXPECTED_TOOLS
    for t in tools.values():
        assert t.annotations.readOnlyHint is True
        assert t.outputSchema is not None, f"{t.name} should declare structured output"


async def test_cost_summary_by_service(server):
    r = await call(server, "get_cost_summary", start_date="2026-10-01", end_date="2026-11-01", top_n=3)
    assert r["currency"] == "USD"
    assert r["top"][0]["key"] == "Amazon EC2"
    assert len(r["top"]) == 3
    assert r["total"] == pytest.approx(sum(x["cost"] for x in r["top"]) + r["other_cost"], abs=0.05)


async def test_account_ids_are_redacted(server):
    r = await call(server, "get_cost_summary", group_by="account")
    keys = {x["key"] for x in r["top"]}
    assert keys == {"****3333", "****6666", "****9999"}


async def test_trend_flags_lambda_spike(server):
    r = await call(server, "get_cost_trend", service="AWS Lambda")
    assert r["series_granularity"] == "daily"
    assert len(r["summary"]["anomalies"]) >= 1


async def test_long_trend_is_downsampled(server):
    r = await call(server, "get_cost_trend", start_date="2026-08-01", end_date="2026-11-28")
    assert r["series_granularity"] == "weekly"


async def test_untagged_resources(server):
    r = await call(server, "find_untagged_resources")
    ids = {i["resource_id"] for i in r["items"]}
    assert "i-0a1b2c3d4e5f60004" in ids  # no tags at all
    assert "db-PAYMENTS01" not in ids  # fully tagged
    assert r["untagged_cost_in_period"] > 0


async def test_rightsizing(server):
    r = await call(server, "get_rightsizing_candidates", max_avg_cpu_pct=10)
    assert {i["resource_id"] for i in r["items"]} == {
        "i-0a1b2c3d4e5f60002", "i-0a1b2c3d4e5f60003", "i-0a1b2c3d4e5f60004"
    }
    assert r["items"][0]["monthly_cost"] >= r["items"][-1]["monthly_cost"]


async def test_commitment_baseline_guards_declining_spend(server):
    r = await call(server, "get_commitment_baseline", service="Amazon RDS")
    assert r["baseline"]["scenarios"][0]["commit_pct_of_p10_baseline"] == 60
    assert r["baseline"]["trend_direction"] == "declining"
    assert "do NOT recommend" in r["recommendation_guard"]
    ec2 = await call(server, "get_commitment_baseline", service="Amazon EC2")
    assert ec2["recommendation_guard"] is None


async def test_range_limit_is_enforced(server):
    with pytest.raises(ToolError, match="maximum is 366"):
        await server.call_tool("get_cost_summary", {"start_date": "2024-01-01", "end_date": "2026-01-01"})


async def test_bad_date_is_explained(server):
    with pytest.raises(ToolError, match="ISO format"):
        await server.call_tool("get_cost_summary", {"start_date": "last month"})


async def test_rate_limit(settings):
    srv = build_server(settings.model_copy(update={"rate_limit_per_minute": 2}))
    await srv.call_tool("get_rightsizing_candidates", {})
    await srv.call_tool("get_rightsizing_candidates", {})
    with pytest.raises(ToolError, match="Rate limit"):
        await srv.call_tool("get_rightsizing_candidates", {})


async def test_backend_errors_do_not_leak(settings):
    class Broken:
        name = "broken"

        def rightsizing(self, _):
            raise RuntimeError("connection to db.internal.corp:5432 refused")

    srv = build_server(settings, provider=Broken())
    with pytest.raises(ToolError) as e:
        await srv.call_tool("get_rightsizing_candidates", {})
    assert "internal.corp" not in str(e.value)
    assert "request_id=" in str(e.value)


def test_scrub():
    assert scrub("arn:aws:ec2:us-east-1:123456789012:instance/i-1") == "arn:aws:ec2:us-east-1:****9012:instance/i-1"
    assert scrub("sub 0f8fad5b-d9cb-469f-a165-70867728950e") == "sub ****-950e"
    assert scrub("x" * 500).endswith("[truncated]")
    assert scrub("ok\x00\x1b") == "ok"


def test_http_without_auth_is_refused():
    with pytest.raises(ValueError, match="Refusing to serve HTTP without auth"):
        Settings(_env_file=None, transport="http", auth_mode="none")
