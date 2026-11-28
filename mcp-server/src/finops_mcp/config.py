"""Configuration from environment variables (prefix FINOPS_), validated at startup."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_DATA_DIR = Path(__file__).resolve().parents[2] / "data"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="FINOPS_", env_file=".env", extra="ignore")

    # Transport
    transport: Literal["stdio", "http"] = "stdio"
    host: str = "127.0.0.1"
    port: int = 8000
    # Host/Origin allow-lists (DNS-rebinding protection). In production set
    # allowed_hosts to your public hostname, e.g. ["finops-mcp.example.com"].
    allowed_hosts: list[str] = Field(default_factory=lambda: ["127.0.0.1:*", "localhost:*"])
    allowed_origins: list[str] = Field(default_factory=list)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    # Auth (OAuth 2.1 resource server). "none" is only allowed with stdio
    # unless allow_insecure_http is set for local testing.
    auth_mode: Literal["none", "jwt"] = "none"
    issuer_url: str | None = None          # e.g. https://login.example.com/
    jwks_url: str | None = None            # e.g. https://login.example.com/.well-known/jwks.json
    resource_url: str | None = None        # this server's public URL; must equal the token's aud
    required_scopes: list[str] = Field(default_factory=lambda: ["finops:read"])
    allow_insecure_http: bool = False

    # Data provider
    provider: Literal["sample", "aws"] = "sample"
    data_dir: Path = DEFAULT_DATA_DIR
    currency: str = "USD"
    required_tags: list[str] = Field(default_factory=lambda: ["team", "env", "cost-center"])

    # Guardrails
    max_range_days: int = 366
    max_results: int = 50
    rate_limit_per_minute: int = 60
    tool_timeout_seconds: float = 30.0
    redact_identifiers: bool = True

    @model_validator(mode="after")
    def _check_security(self) -> "Settings":
        if self.auth_mode == "jwt":
            missing = [n for n in ("issuer_url", "jwks_url", "resource_url") if not getattr(self, n)]
            if missing:
                raise ValueError(f"auth_mode=jwt requires: {', '.join('FINOPS_' + m.upper() for m in missing)}")
        if self.transport == "http" and self.auth_mode == "none" and not self.allow_insecure_http:
            raise ValueError(
                "Refusing to serve HTTP without auth. Set FINOPS_AUTH_MODE=jwt, "
                "or FINOPS_ALLOW_INSECURE_HTTP=true for local testing only."
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
