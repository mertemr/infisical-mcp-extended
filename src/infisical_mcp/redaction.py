"""Optional masking of secret values before they reach the model's context."""

from __future__ import annotations

from typing import Any

MASK = "[REDACTED]"
SECRET_VALUE_KEYS = frozenset({"secretValue"})


def redact(payload: Any, enabled: bool) -> Any:
    """Return a copy with every secret value masked. Metadata is preserved."""
    if not enabled:
        return payload
    if isinstance(payload, dict):
        return {
            key: MASK if key in SECRET_VALUE_KEYS else redact(value, True)
            for key, value in payload.items()
        }
    if isinstance(payload, list):
        return [redact(item, True) for item in payload]
    return payload
