"""Entry point: `python -m finops_mcp` (or the `finops-mcp` script)."""

from __future__ import annotations

import json
import logging
import sys

from .config import get_settings
from .server import build_server


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        if isinstance(getattr(record, "audit", None), dict):
            entry.update(record.audit)
        if record.exc_info:
            entry["exc"] = self.formatException(record.exc_info)
        return json.dumps(entry)


def main() -> None:
    settings = get_settings()
    # Logs go to stderr: with stdio transport, stdout carries the MCP protocol itself.
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(JsonFormatter())
    logging.basicConfig(level=settings.log_level, handlers=[handler], force=True)
    mcp = build_server(settings)

    if settings.transport == "stdio":
        mcp.run("stdio")
        return

    import uvicorn

    uvicorn.run(
        mcp.streamable_http_app(),
        host=settings.host,
        port=settings.port,
        log_level=settings.log_level.lower(),
        proxy_headers=True,  # trust X-Forwarded-* from the load balancer (see forwarded_allow_ips)
        server_header=False,
    )


if __name__ == "__main__":
    main()
