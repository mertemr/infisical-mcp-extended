"""Environment parsing and privilege gating."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

Mode = Literal["read-only", "write", "admin"]
AuthMethod = Literal["universal-auth", "access-token", "infisical-cli"]
AUTH_METHODS: tuple[AuthMethod, ...] = ("universal-auth", "access-token", "infisical-cli")

MODE_ORDER: tuple[Mode, ...] = ("read-only", "write", "admin")
TOOLSETS: tuple[str, ...] = ("core", "secrets", "syncs", "governance", "org", "kms")

DEFAULT_HOST_URL = "https://app.infisical.com"
DEFAULT_CLI_PATH = "infisical"
_TRUTHY = {"1", "true", "yes", "on"}


class ConfigError(Exception):
    """Raised when the environment is missing or contradictory."""


def _normalise_host(raw: str) -> str:
    host = raw.strip().rstrip("/")
    if host.endswith("/api"):
        host = host[: -len("/api")]
    return host


@dataclass(frozen=True, slots=True)
class Config:
    auth_method: AuthMethod
    token: str | None
    client_id: str | None
    client_secret: str | None
    host_url: str
    mode: Mode
    toolsets: frozenset[str]
    redact_secret_values: bool
    cli_path: str = DEFAULT_CLI_PATH

    @classmethod
    def from_env(cls, env: Mapping[str, str]) -> Config:
        auth_method = (env.get("INFISICAL_AUTH_METHOD") or "universal-auth").strip()
        if auth_method not in AUTH_METHODS:
            raise ConfigError(f"INFISICAL_AUTH_METHOD must be one of {', '.join(AUTH_METHODS)}, got {auth_method!r}")

        token = (env.get("INFISICAL_TOKEN") or "").strip() or None
        client_id = (env.get("INFISICAL_UNIVERSAL_AUTH_CLIENT_ID") or "").strip() or None
        client_secret = (env.get("INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET") or "").strip() or None

        if auth_method == "access-token" and token is None:
            raise ConfigError("INFISICAL_AUTH_METHOD is 'access-token' but INFISICAL_TOKEN is not set")
        if auth_method == "universal-auth" and (client_id is None or client_secret is None):
            raise ConfigError(
                "INFISICAL_AUTH_METHOD is 'universal-auth' but "
                "INFISICAL_UNIVERSAL_AUTH_CLIENT_ID or "
                "INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET is not set"
            )

        mode = (env.get("INFISICAL_MCP_MODE") or "write").strip()
        if mode not in MODE_ORDER:
            raise ConfigError(f"INFISICAL_MCP_MODE must be one of {', '.join(MODE_ORDER)}, got {mode!r}")

        raw_toolsets = env.get("INFISICAL_MCP_TOOLSETS")
        if raw_toolsets is None or not raw_toolsets.strip():
            toolsets = frozenset({"core", "secrets"})
        else:
            names = {part.strip() for part in raw_toolsets.split(",") if part.strip()}
            if not names:
                raise ConfigError(
                    f"INFISICAL_MCP_TOOLSETS has no usable entries, got {raw_toolsets!r}. "
                    f"Valid toolsets: {', '.join(TOOLSETS)}"
                )
            unknown = sorted(names - set(TOOLSETS))
            if unknown:
                raise ConfigError(f"Unknown toolset(s): {', '.join(unknown)}. Valid toolsets: {', '.join(TOOLSETS)}")
            toolsets = frozenset(names)

        redact = (env.get("INFISICAL_REDACT_SECRET_VALUES") or "").strip().lower()

        return cls(
            auth_method=auth_method,  # type: ignore[arg-type]
            token=token,
            client_id=client_id,
            client_secret=client_secret,
            host_url=_normalise_host(env.get("INFISICAL_HOST_URL") or DEFAULT_HOST_URL),
            mode=mode,  # type: ignore[arg-type]
            toolsets=toolsets,
            redact_secret_values=redact in _TRUTHY,
            cli_path=(env.get("INFISICAL_CLI_PATH") or "").strip() or DEFAULT_CLI_PATH,
        )

    def is_enabled(self, toolset: str, min_mode: Mode) -> bool:
        if toolset not in self.toolsets:
            return False
        return MODE_ORDER.index(self.mode) >= MODE_ORDER.index(min_mode)
