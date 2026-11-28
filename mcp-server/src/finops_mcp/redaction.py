"""Output scrubbing applied before anything reaches the model context.

Implements docs/data-safety.md: mask account IDs and ARNs, and neutralise
data-borne prompt injection (very long strings, control characters).
"""

from __future__ import annotations

import re

_AWS_ACCOUNT = re.compile(r"(?<!\d)(\d{8})(\d{4})(?!\d)")  # 12-digit account id
_GUID = re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-([0-9a-fA-F]{12})\b")
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
MAX_STRING = 200


def scrub(value: str, *, redact_ids: bool = True) -> str:
    value = _CONTROL.sub("", value)
    if redact_ids:
        value = _AWS_ACCOUNT.sub(lambda m: "****" + m.group(2), value)
        value = _GUID.sub(lambda m: "****-" + m.group(1)[-4:], value)
    if len(value) > MAX_STRING:
        value = value[:MAX_STRING] + "…[truncated]"
    return value
