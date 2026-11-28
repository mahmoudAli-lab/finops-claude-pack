# Choosing and Designing a Production MCP Server

This guide walks through the decisions in order. Each step ends with the choice
made for the `finops-mcp` reference server in this folder, so you can see one
worked example end to end.

---

## Step 1: Decide whether you need an MCP server at all

| Situation | Better fit |
|---|---|
| Claude only needs instructions, templates, or a workflow | A **Skill** (`skills/` in this repo) |
| One-off analysis of a file the user already has | Upload the file; no server |
| Claude must read **live** systems, or the same tool is reused across many users or clients | **MCP server** |
| Claude must take **actions** in a system (create a ticket, tag a resource) | MCP server, with approvals and audit |

**FinOps choice:** skills hold the method (how to review costs). The MCP server
holds the **data access** (what the costs are). Keep them separate: skills change
weekly, data access changes rarely and needs security review.

---

## Step 2: Define the tool surface (design this before writing code)

Rules that hold up in production:

1. **Design tools around tasks, not API endpoints.** `get_cost_summary(group_by=team)`
   beats exposing `ce:GetCostAndUsage` with 20 raw parameters. The model calls
   tools more reliably when each one maps to a question a user would ask.
2. **Keep the tool count small (roughly 5 to 15).** Every tool description takes up
   context, and overlapping tools confuse tool selection.
3. **Use typed, bounded inputs.** Use enums for `group_by`, date ranges with a
   maximum span, and caps on result counts. Never accept free-form query strings
   unless the backend is built for them.
4. **Return structured output, small and pre-aggregated.** Do the math on the
   server and return totals, top-N, and percent changes. Don't stream 100k rows
   into the context.
5. **Separate read tools from write tools.** Mark reads with `readOnlyHint`. Put
   write tools behind a separate scope, or in a separate server.
6. **Write error messages for the model.** `"Date range exceeds 366 days; narrow
   start_date"` lets the model fix its own call.

| Primitive | Use it for | FinOps example |
|---|---|---|
| **Tools** | Actions or queries the model decides to call | `get_cost_summary`, `find_untagged_resources` |
| **Resources** | Read-only context the client/user attaches | `finops://policy/tagging` (the required-tag policy) |
| **Prompts** | Reusable, user-triggered templates | `monthly_cost_review` |

**FinOps choice:** 5 read-only tools, 1 resource, 1 prompt. No write tools in v1.

---

## Step 3: Choose the transport

| | **stdio** | **Streamable HTTP** |
|---|---|---|
| Runs where | On the user's machine, launched by the client | As a remote service (container, VM, serverless) |
| Users | One | Many |
| Auth | OS user plus local credentials | OAuth 2.1 bearer tokens (required) |
| Secrets | On each laptop | Server-side only (better) |
| Ops | None | Deploy, scale, monitor |
| Pick when | Personal tooling, prototypes, local files | Team or company use, shared data, compliance |

> SSE (the old HTTP+SSE transport) is deprecated. Use Streamable HTTP for new
> remote servers.

**FinOps choice:** support both from one codebase. stdio is for local
development. Streamable HTTP is for production, so billing credentials never
leave the server and every call is audited.

---

## Step 4: Choose stateful vs stateless

| | Stateless (`stateless_http=True`) | Stateful sessions |
|---|---|---|
| Scaling | Any replica serves any request; plain round-robin load balancer | Needs sticky sessions or a shared event store |
| Supports | Request/response tools | Server-initiated requests (sampling, elicitation), resumable streams, progress over long calls |
| Pick when | Tools finish in seconds (most data tools) | Long-running jobs, or the server needs to ask the client something |

**FinOps choice:** stateless with JSON responses (`json_response=True`). Cost
queries are short, so horizontal scaling stays trivial.

---

## Step 5: Design authentication and authorization

For remote servers the MCP spec follows OAuth 2.1:

- The **MCP server is a Resource Server**. It **validates** tokens and does not
  issue them.
- Your existing IdP (Entra ID, Okta, Auth0, Keycloak, Cognito) is the
  **Authorization Server**.
- The server publishes **Protected Resource Metadata**
  (`/.well-known/oauth-protected-resource`), so clients discover the IdP
  automatically.
- On every request, validate the **signature (JWKS), `iss`, `aud`** (the audience
  must be *this* server, which stops token passthrough), **`exp`**, and the
  **scopes**.

```
 Claude client ──(1) discovers IdP via /.well-known/oauth-protected-resource──▶ MCP server
      │
      └─(2) OAuth 2.1 + PKCE login──▶ IdP ──(3) access token (aud = MCP server URL)
      │
      └─(4) Authorization: Bearer <token> ──▶ MCP server ──validates via JWKS──▶ tools
                                                   │
                                                   └─(5) own service credentials ──▶ AWS / Azure / GCP
```

Authorization rules:

- **Don't pass the user's token through to downstream APIs.** The server calls
  the cloud APIs with its own least-privilege credentials, such as an IAM role
  with `ce:Get*` and `tag:GetResources` only.
- Use scopes to separate capability levels, for example `finops:read` now and
  `finops:write` later.
- For per-team data restrictions, map a token claim (such as `groups`) to a
  filter applied **on the server**. Don't rely on the model to filter.

**FinOps choice:** JWT validation against the IdP's JWKS, required scope
`finops:read`, and audience checked against the server URL. Auth is off only for
stdio/local.

---

## Step 6: Separate the layers in the code

```
┌──────────────────────────────────────────────────────────┐
│ Transport      stdio | Streamable HTTP (+ /healthz)      │  server.py / __main__.py
├──────────────────────────────────────────────────────────┤
│ Auth           JWT verifier, scopes, audience            │  auth.py
├──────────────────────────────────────────────────────────┤
│ Guardrails     rate limit · input bounds · timeouts ·    │  guardrails.py, redaction.py
│                redaction · audit log                     │
├──────────────────────────────────────────────────────────┤
│ Tools          thin: validate → call provider → shape    │  server.py
├──────────────────────────────────────────────────────────┤
│ Domain logic   trends, baselines, percentiles            │  analytics.py
├──────────────────────────────────────────────────────────┤
│ Providers      CostProvider interface                    │  providers/
│                ├─ SampleCsvProvider (FOCUS CSV export)   │
│                └─ AwsCostExplorerProvider                │
└──────────────────────────────────────────────────────────┘
```

Why: tools stay thin and testable, cloud backends can be swapped without
changing tool contracts, and the guardrails apply to every tool in one place.

---

## Step 7: Build in the guardrails

| Risk | Control | Where |
|---|---|---|
| Huge or expensive queries | Max date span, result-count caps, enums | `guardrails.py` |
| Runaway agent loops | Per-subject rate limit (move to the gateway when running several replicas) | `guardrails.py` |
| Slow backends hang the client | Per-call timeout | `server.py` (`_run`) |
| Leaking account IDs or ARNs into the model context | Redaction on output (see `docs/data-safety.md`) | `redaction.py` |
| Prompt injection via data (such as a malicious tag value) | Return data as structured fields, never as instructions; truncate long strings | `redaction.py` |
| No accountability | Structured audit log: who, which tool, arguments, duration, outcome | `guardrails.py` |
| DNS rebinding on local HTTP | Host/Origin allow-list (`transport_security`) | `server.py` |
| Over-privileged credentials | Read-only IAM role; no write tools | deployment |

---

## Step 8: Choose the deployment target

| Option | Good for | Watch out for |
|---|---|---|
| **Container on ECS/Fargate, Cloud Run, Azure Container Apps** | Default choice; stateless HTTP scales cleanly | Put TLS and the WAF at the load balancer |
| Kubernetes | You already run k8s | More to operate |
| Serverless functions (Lambda etc.) | Spiky, low traffic | Cold starts; stateless mode only |
| Behind an API gateway | Central auth, rate limits, quotas across many MCP servers | Extra hop |

Checklist for production:

- [ ] TLS everywhere; the server only listens on a private network behind the load balancer
- [ ] Runs as a non-root user with a read-only filesystem
- [ ] Secrets from a secret manager or workload identity, never baked into the image
- [ ] `/healthz` wired to load balancer health checks
- [ ] JSON logs shipped to your log platform; alerts on error rate and latency
- [ ] Minimum 2 replicas
- [ ] Versioned image tags; roll back by redeploying the previous tag

---

## Step 9: Test and evaluate

1. **Unit tests** for providers and analytics (`tests/`).
2. **Contract tests:** list the tools and check that names and schemas don't change by accident.
3. **MCP Inspector** (`npx @modelcontextprotocol/inspector`) for manual checks over each transport.
4. **Model evals:** 10 to 20 real user questions ("why did EC2 jump last week?").
   Check that the right tool is chosen with valid arguments. Rewrite tool
   descriptions when the model picks wrong.
5. **Security tests:** expired token, wrong audience, missing scope, oversized
   date range, flooding (rate limit).

---

## Step 10: Operate and evolve

- **Version tool contracts.** Add optional parameters freely. Renaming or
  removing a tool or parameter is a breaking change, so release it as a new tool
  name and deprecate the old one.
- **Watch the metrics:** calls per tool, error rate, p95 latency, and rate-limit hits per subject.
- **Add write tools last.** Gate them behind `finops:write`, require
  confirmation, support dry runs, and audit them separately.

---

## Decision summary for `finops-mcp`

| Decision | Choice |
|---|---|
| Language/SDK | Python, official `mcp` SDK (FastMCP) |
| Transport | stdio (local) + Streamable HTTP (prod) |
| State | Stateless, JSON responses |
| Auth | OAuth 2.1 resource server, JWT via JWKS, scope `finops:read` |
| Tools | 5 read-only, task-shaped, bounded |
| Data | Provider interface: FOCUS CSV (sample) and AWS Cost Explorer |
| Safety | Redaction, rate limit, timeouts, audit log |
| Deploy | Non-root container, 2+ replicas behind a TLS load balancer |
