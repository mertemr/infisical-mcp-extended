"""Optional masking of secret values before they reach the model's context."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

MASK = "[REDACTED]"

# Secret reads: the value sits under a known scalar key, so masking it by name
# leaves every useful field (key, path, tags, metadata) intact.
SECRET_VALUE_KEYS = frozenset({"secretValue"})

# Dynamic-secret leases: Infisical's published schema types the lease payload as
# `data` and `config` with no inner shape, because the keys are provider-specific
# (a postgres lease returns username/password, an AWS one returns an access key
# pair). There is no scalar key to match on, so the whole container is masked.
#
# Scoped deliberately rather than added to the global set: `data` is a generic key
# name and masking it everywhere would blank unrelated responses.
LEASE_CREDENTIAL_KEYS = frozenset({"data", "config"})


def redact(
    payload: Any,
    enabled: bool,
    keys: Iterable[str] = SECRET_VALUE_KEYS,
) -> Any:
    """Return a copy with the named keys masked. Everything else is preserved.

    `keys` names what to blank. Secret reads pass the default; dynamic-secret
    leases pass the union with `LEASE_CREDENTIAL_KEYS`, because a lease's
    credentials arrive in an untyped container rather than under a known scalar.
    """
    if not enabled:
        return payload
    targets = frozenset(keys)
    return _walk(payload, targets)


def _walk(payload: Any, targets: frozenset[str]) -> Any:
    if isinstance(payload, dict):
        return {
            key: MASK if key in targets else _walk(value, targets)
            for key, value in payload.items()
        }
    if isinstance(payload, list):
        return [_walk(item, targets) for item in payload]
    return payload
