"""End-to-end over Streamable HTTP with real JWT validation (local RSA key, fake JWKS)."""

from __future__ import annotations

import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from starlette.testclient import TestClient

from finops_mcp import server as server_mod
from finops_mcp.auth import JwtTokenVerifier
from finops_mcp.config import DEFAULT_DATA_DIR, Settings
from finops_mcp.server import build_server

ISSUER = "https://idp.example.com/"
AUDIENCE = "http://testserver/mcp"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


class FakeJwks:
    class _K:
        key = KEY.public_key()

    def get_signing_key_from_jwt(self, _token):
        return self._K()


def make_token(*, key=KEY, aud=AUDIENCE, iss=ISSUER, scope="finops:read", exp_in=300) -> str:
    now = int(time.time())
    return jwt.encode(
        {"sub": "user-42", "iss": iss, "aud": aud, "scope": scope, "iat": now, "exp": now + exp_in},
        key,
        algorithm="RS256",
    )


@pytest.fixture
def client(monkeypatch):
    real = JwtTokenVerifier
    monkeypatch.setattr(server_mod, "JwtTokenVerifier", lambda **kw: real(**kw, jwks_client=FakeJwks()))
    settings = Settings(
        _env_file=None,
        transport="http",
        auth_mode="jwt",
        issuer_url=ISSUER,
        jwks_url="https://idp.example.com/jwks",
        resource_url=AUDIENCE,
        allowed_hosts=["testserver"],
        data_dir=DEFAULT_DATA_DIR,
    )
    app = build_server(settings).streamable_http_app()
    with TestClient(app) as c:
        yield c


HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
INIT = {
    "jsonrpc": "2.0", "id": 1, "method": "initialize",
    "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}},
}


def post(client, token=None, body=INIT):
    h = dict(HEADERS)
    if token:
        h["Authorization"] = f"Bearer {token}"
    return client.post("/mcp", json=body, headers=h)


def test_health_is_public(client):
    assert client.get("/healthz").json()["status"] == "ok"


def test_protected_resource_metadata(client):
    r = client.get("/.well-known/oauth-protected-resource/mcp")
    assert r.status_code == 200
    assert ISSUER.rstrip("/") in str(r.json()["authorization_servers"])


def test_missing_token_401(client):
    r = post(client)
    assert r.status_code == 401
    assert "resource_metadata" in r.headers.get("www-authenticate", "")


@pytest.mark.parametrize(
    "token_kwargs",
    [
        {"aud": "https://some-other-api"},  # token minted for another service (passthrough)
        {"iss": "https://evil.example.com/"},
        {"key": OTHER_KEY},  # bad signature
        {"exp_in": -3600},  # expired
    ],
)
def test_invalid_tokens_rejected(client, token_kwargs):
    assert post(client, make_token(**token_kwargs)).status_code == 401


def test_missing_scope_403(client):
    assert post(client, make_token(scope="profile")).status_code == 403


def test_valid_token_can_call_tool(client):
    token = make_token()
    assert post(client, token).status_code == 200
    call = {
        "jsonrpc": "2.0", "id": 2, "method": "tools/call",
        "params": {"name": "get_rightsizing_candidates", "arguments": {"max_avg_cpu_pct": 10}},
    }
    r = post(client, token, call)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["result"]["isError"] is False
    assert body["result"]["structuredContent"]["candidate_count"] == 3


def test_unknown_host_rejected(client):
    h = dict(HEADERS, Authorization=f"Bearer {make_token()}", Host="attacker.example")
    assert client.post("/mcp", json=INIT, headers=h).status_code == 421
