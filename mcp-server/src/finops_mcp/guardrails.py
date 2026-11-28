"""Cross-cutting controls: input bounds, rate limiting, audit logging."""

from __future__ import annotations

import hashlib
import json
import logging
import threading
import time
import uuid
from collections import defaultdict, deque
from contextlib import contextmanager
from datetime import date, timedelta

from mcp.server.fastmcp.exceptions import ToolError

audit_log = logging.getLogger("finops_mcp.audit")


def parse_range(
    start_date: str | None,
    end_date: str | None,
    *,
    default_days: int,
    max_days: int,
    today: date | None = None,
) -> tuple[date, date]:
    """Return [start, end). end defaults to today (exclusive), start to end - default_days."""
    today = today or date.today()
    try:
        end = date.fromisoformat(end_date) if end_date else today
        start = date.fromisoformat(start_date) if start_date else end - timedelta(days=default_days)
    except ValueError as e:
        raise ToolError(f"Dates must be ISO format YYYY-MM-DD ({e}).") from e
    if start >= end:
        raise ToolError("start_date must be before end_date (end_date is exclusive).")
    if (end - start).days > max_days:
        raise ToolError(f"Date range is {(end - start).days} days; maximum is {max_days}. Narrow the range.")
    if end > today + timedelta(days=1):
        raise ToolError("end_date is in the future.")
    return start, end


class RateLimiter:
    """Sliding-window limiter per subject. In-process only: with several
    replicas, enforce the real limit at the API gateway / load balancer."""

    def __init__(self, per_minute: int):
        self._limit = per_minute
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, subject: str) -> None:
        if self._limit <= 0:
            return
        now = time.monotonic()
        with self._lock:
            q = self._hits[subject]
            while q and now - q[0] > 60:
                q.popleft()
            if len(q) >= self._limit:
                raise ToolError(f"Rate limit of {self._limit} calls/minute reached. Wait and retry.")
            q.append(now)


@contextmanager
def audited(tool: str, subject: str, args: dict):
    """Emit one structured audit record per tool call (who, what, how long, outcome).
    Arguments are hashed + listed by name so logs don't become a second data store."""
    request_id = uuid.uuid4().hex[:12]
    started = time.perf_counter()
    record = {
        "event": "tool_call",
        "request_id": request_id,
        "tool": tool,
        "subject": subject,
        "arg_names": sorted(k for k, v in args.items() if v is not None),
        "args_sha256": hashlib.sha256(json.dumps(args, sort_keys=True, default=str).encode()).hexdigest()[:16],
    }
    try:
        yield request_id
        record["outcome"] = "ok"
    except ToolError as e:
        record.update(outcome="rejected", reason=str(e))
        raise
    except Exception as e:
        record.update(outcome="error", error_type=type(e).__name__)
        raise
    finally:
        record["duration_ms"] = round((time.perf_counter() - started) * 1000, 1)
        # Structured fields travel via `extra`; the JSON formatter in __main__ flattens them.
        audit_log.info("tool_call", extra={"audit": record})
