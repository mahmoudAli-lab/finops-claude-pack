"""OAuth 2.1 resource-server token validation.

The MCP server never issues tokens. Your IdP (Entra ID, Okta, Auth0, Keycloak,
Cognito, ...) issues them; we verify signature (JWKS), issuer, audience,
expiry and scopes on every request.
"""

from __future__ import annotations

import logging
import time

import anyio
import jwt
from mcp.server.auth.provider import AccessToken

log = logging.getLogger("finops_mcp.auth")

ALLOWED_ALGORITHMS = ["RS256", "RS384", "RS512", "ES256", "ES384", "PS256"]


def _extract_scopes(claims: dict) -> list[str]:
    # "scope": "a b c" (RFC 8693 / Okta / Auth0) or "scp": [...] / "a b" (Entra ID)
    raw = claims.get("scope", claims.get("scp", []))
    if isinstance(raw, str):
        return raw.split()
    return [str(s) for s in raw]


class JwtTokenVerifier:
    def __init__(
        self,
        *,
        jwks_url: str,
        issuer: str,
        audience: str,
        leeway_seconds: int = 30,
        jwks_client: jwt.PyJWKClient | None = None,
    ):
        self._jwks = jwks_client or jwt.PyJWKClient(jwks_url, cache_keys=True, lifespan=3600)
        self._issuer = issuer
        self._audience = audience
        self._leeway = leeway_seconds

    def _decode(self, token: str) -> dict:
        signing_key = self._jwks.get_signing_key_from_jwt(token)
        return jwt.decode(
            token,
            signing_key.key,
            algorithms=ALLOWED_ALGORITHMS,  # never allow "none" or HS* with public keys
            audience=self._audience,  # token must be minted for THIS server (no passthrough)
            issuer=self._issuer,
            leeway=self._leeway,
            options={"require": ["exp", "iss", "aud", "sub"]},
        )

    async def verify_token(self, token: str) -> AccessToken | None:
        try:
            # JWKS fetch is blocking I/O; keep it off the event loop.
            claims = await anyio.to_thread.run_sync(self._decode, token)
        except jwt.PyJWTError as e:
            log.info("token rejected: %s", type(e).__name__)
            return None
        except Exception:  # JWKS endpoint down, etc. Fail closed.
            log.exception("token verification error")
            return None

        exp = int(claims["exp"])
        if exp < time.time() - self._leeway:
            return None
        return AccessToken(
            token=token,
            client_id=str(claims.get("client_id") or claims.get("azp") or claims["sub"]),
            scopes=_extract_scopes(claims),
            expires_at=exp,
            resource=self._audience,
            subject=str(claims["sub"]),
        )
