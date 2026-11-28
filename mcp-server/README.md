# finops-mcp: production-style FinOps MCP server

A read-only MCP server that gives Claude live cost data. The skills in
`../skills/` supply the method; this server supplies the facts.

**Start with [ARCHITECTURE.md](ARCHITECTURE.md).** It walks through the 10
steps for choosing and designing a production MCP server, and how each one was
decided here.

## Tools

| Tool | Answers | Pairs with skill |
|---|---|---|
| `get_cost_summary` | Where is the money going (by service / account / region / team)? | finops-cost-review, finops-exec-report |
| `get_cost_trend` | Did costs spike? Week-over-week change and anomaly days | finops-cost-review |
| `find_untagged_resources` | What spend can't be allocated? | finops-tagging-governance |
| `get_rightsizing_candidates` | Which instances are idle or oversized? | finops-rightsizing |
| `get_commitment_baseline` | What is the safe baseline to commit to? | finops-commitment-planner |

Also included: the resource `finops://policy/tagging` and the prompt `monthly_cost_review`.

## Layout

```
src/finops_mcp/
  __main__.py      entry point (stdio | http), JSON logs to stderr
  config.py        env settings (FINOPS_*), refuses insecure HTTP
  server.py        tools, resource, prompt, /healthz
  auth.py          OAuth 2.1 resource server: JWT via JWKS (iss, aud, exp, scope)
  guardrails.py    date bounds, rate limit, audit log
  redaction.py     masks account IDs / GUIDs, strips control chars, truncates
  analytics.py     trend, anomalies, percentiles, commitment baseline
  providers/       CostProvider interface + sample FOCUS CSV + AWS Cost Explorer
data/              fictional sample data (regenerate: python scripts/make_sample_data.py)
tests/             tool contract, guardrails, JWT and HTTP end-to-end
```

## 1. Run locally (stdio)

```bash
cd mcp-server
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest                                            # 24 tests
```

Connect it to Claude Code:

```bash
claude mcp add finops -- python -m finops_mcp
```

Or add it to Claude Desktop (`claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "finops": { "command": "python", "args": ["-m", "finops_mcp"] }
  }
}
```

Use the `python` from the venv where you installed the package (full path on
Windows). Then ask: *"Use the finops tools to review last month's costs by team
and find untagged spend."*

Inspect the server manually: `npx @modelcontextprotocol/inspector python -m finops_mcp`

## 2. Use your own data

- **CSV:** export billing in FOCUS format and put `costs.csv` (and optionally
  `utilization.csv`) in a folder. Then set `FINOPS_DATA_DIR`. Column definitions
  are in `providers/sample.py`.
- **AWS:** `pip install -e ".[aws]"`, then set `FINOPS_PROVIDER=aws`. Give the
  role only `ce:GetCostAndUsage`, `ce:GetRightsizingRecommendation`, and
  `tag:GetResources`. Cost Explorer charges per request.
  *The AWS provider is not yet tested against a live account; validate it in a
  sandbox account first.*
- **Azure / GCP:** implement the four methods of `CostProvider` in
  `providers/base.py` and register the new provider in `providers/__init__.py`.

## 3. Deploy (Streamable HTTP)

1. **Register the server in your IdP** as an API/resource with
   audience = `https://finops-mcp.example.com/mcp` and scope `finops:read`.
2. **Configure** (see `.env.example`):
   ```
   FINOPS_TRANSPORT=http
   FINOPS_AUTH_MODE=jwt
   FINOPS_ISSUER_URL=https://login.example.com/
   FINOPS_JWKS_URL=https://login.example.com/.well-known/jwks.json
   FINOPS_RESOURCE_URL=https://finops-mcp.example.com/mcp
   FINOPS_ALLOWED_HOSTS=["finops-mcp.example.com"]
   ```
3. **Build and run** the container (2+ replicas, behind a TLS load balancer,
   with the health check on `/healthz`):
   ```bash
   docker build -t finops-mcp:0.1.0 .
   docker run -p 8000:8000 --env-file .env finops-mcp:0.1.0
   ```
   *The Dockerfile has not been built in this environment yet; run the build
   once locally before you deploy.*
4. **Connect clients:** `claude mcp add --transport http finops https://finops-mcp.example.com/mcp`.
   The client discovers the IdP from `/.well-known/oauth-protected-resource/mcp`
   and runs the OAuth login.

The server refuses to start in HTTP mode without auth, unless
`FINOPS_ALLOW_INSECURE_HTTP=true` (local testing only).

## Security properties (each one is tested)

- Rejects tokens with a missing or invalid signature, the wrong issuer, the wrong audience, or an expired `exp` (401). A missing scope returns 403.
- Rejects unknown `Host` headers (421, DNS-rebinding protection).
- Masks account IDs in output; backend errors return a request id, not internal details.
- Enforces a per-subject rate limit, a maximum date span, result caps, and a per-call timeout.
- Writes one JSON audit line per tool call (subject, tool, argument hash, outcome, duration).
