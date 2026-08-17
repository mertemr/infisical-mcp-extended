"""Tool declaration, privilege filtering and uniform error handling."""

from __future__ import annotations

import functools
import inspect
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from .client import InfisicalClient, InfisicalError
from .config import Config, Mode

READ_METHODS = frozenset({"GET"})
DESTRUCTIVE_METHODS = frozenset({"DELETE"})
IDEMPOTENT_METHODS = frozenset({"GET", "PUT", "PATCH", "DELETE"})


@dataclass(frozen=True, slots=True)
class ToolSpec:
    """What a tool is called, who may use it, and which endpoints it targets.

    `endpoints` is what the contract test checks against the generated API
    contract. Consolidated tools list every family they route to; a tool that
    touches no endpoint leaves the tuple empty.
    """

    name: str
    toolset: str
    min_mode: Mode
    endpoints: tuple[tuple[str, str], ...]


ACRONYMS = {"api": "API", "kms": "KMS", "pki": "PKI", "ttl": "TTL"}


def _title_from(name: str) -> str:
    """'create-project-role' -> 'Create project role', for the client's tool picker."""
    words = [ACRONYMS.get(word, word) for word in name.split("-")]
    first = words[0]
    words[0] = first if first in ACRONYMS.values() else first.capitalize()
    return " ".join(words)


def build_annotations(
    name: str,
    min_mode: Mode,
    endpoints: tuple[tuple[str, str], ...],
    *,
    read_only: bool | None = None,
    destructive: bool | None = None,
    open_world: bool | None = None,
) -> ToolAnnotations:
    """Derive the MCP annotations a client uses to group tools by permission.

    Without these a client has no way to tell a listing apart from a deletion and
    files every tool under one bucket. The mapping is deliberately aligned with
    this server's own mode tiers so the two agree:

    - `read_only_hint` is true only when every declared endpoint is a GET. A tool
      with no endpoint at all (the permission catalog) is read-only by definition.
    - `destructive_hint` is true for any DELETE, and for every `admin` tool. Admin
      here means the tool changes who can reach secrets — roles, memberships,
      privileges, project and environment deletion. Granting access is not
      "destructive" in the narrow sense, but it belongs in the same
      highest-caution bucket, and putting it anywhere else would understate it.
    - `open_world_hint` is true whenever the tool reaches Infisical.

    The three overrides exist for `infisical-api-request`, which breaks every
    derivation: its `min_mode` is `read-only` because GET must work in every mode
    yet at `admin` it can call any endpoint, and it declares no endpoints at all
    because it is a catch-all — so deriving would advertise a tool that mutates as
    read-only and a tool that calls anything as not reaching the outside world.
    """
    methods = {method.upper() for method, _ in endpoints}
    derived_read_only = methods <= READ_METHODS
    derived_destructive = bool(methods & DESTRUCTIVE_METHODS) or min_mode == "admin"
    return ToolAnnotations(
        title=_title_from(name),
        readOnlyHint=derived_read_only if read_only is None else read_only,
        destructiveHint=derived_destructive if destructive is None else destructive,
        idempotentHint=bool(methods) and methods <= IDEMPOTENT_METHODS,
        openWorldHint=bool(endpoints) if open_world is None else open_world,
    )


class ToolRegistry:
    def __init__(self, mcp: MCPServer, client: InfisicalClient, config: Config) -> None:
        self.mcp = mcp
        self.client = client
        self.config = config
        self.specs: list[ToolSpec] = []
        self._registered: list[str] = []

    def registered_names(self) -> list[str]:
        return list(self._registered)

    def _registered_tool(self, name: str) -> Any:
        """The MCP-side tool record, with an error that says what went wrong.

        Reaching through the SDK's private tool manager is deliberate and confined
        to this one method: it is the only supported way to get at a registered
        tool's callable and schema, and keeping it here means an SDK change is a
        one-line fix rather than a sweep through eleven test modules.
        """
        tool = self.mcp._tool_manager.get_tool(name)
        if tool is None:
            declared = any(spec.name == name for spec in self.specs)
            reason = (
                f"declared but not registered under mode={self.config.mode!r} with "
                f"toolsets={','.join(sorted(self.config.toolsets))}"
                if declared
                else "not declared by any tool module"
            )
            raise LookupError(f"No registered tool named {name!r}: {reason}")
        return tool

    def handler(self, name: str) -> Callable[..., Any]:
        """The registered handler for a tool, for tests and the contract check."""
        return self._registered_tool(name).fn

    def schema(self, name: str) -> dict[str, Any]:
        """The tool's generated JSON Schema for its arguments."""
        return self._registered_tool(name).parameters

    def tool(
        self,
        *,
        name: str,
        toolset: str,
        min_mode: Mode,
        endpoints: tuple[tuple[str, str], ...] = (),
        read_only: bool | None = None,
        destructive: bool | None = None,
        open_world: bool | None = None,
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        """Declare a tool. Registers it only when the config permits.

        `read_only`, `destructive` and `open_world` override the annotation
        derivation; see `build_annotations`. Leave them unset unless the tool's real
        behaviour differs from what its mode and endpoints imply.
        """
        if any(spec.name == name for spec in self.specs):
            raise ValueError(f"Duplicate tool name: {name}")

        def decorate(fn: Callable[..., Any]) -> Callable[..., Any]:
            self.specs.append(ToolSpec(name, toolset, min_mode, endpoints))

            @functools.wraps(fn)
            async def wrapper(*args: Any, **kwargs: Any) -> Any:
                try:
                    return await fn(*args, **kwargs)
                except InfisicalError as exc:
                    return exc.as_dict()
                except ValueError as exc:
                    # Deliberately broad: PermissionValidationError and the handlers'
                    # own argument guards are all ValueErrors, and turning them into a
                    # payload is what lets a model correct itself instead of seeing a
                    # traceback. The cost is that an unrelated ValueError from deeper in
                    # a handler is reported the same way, so a genuine bug can read as
                    # tidy user error. Accepted; anything that is not a ValueError or an
                    # InfisicalError still propagates.
                    return {"error": {"status": 0, "message": str(exc), "requestId": None}}

            if self.config.is_enabled(toolset, min_mode):
                self.mcp.add_tool(
                    wrapper,
                    name=name,
                    description=inspect.getdoc(fn) or name,
                    annotations=build_annotations(
                        name,
                        min_mode,
                        endpoints,
                        read_only=read_only,
                        destructive=destructive,
                        open_world=open_world,
                    ),
                )
                self._registered.append(name)
            return wrapper

        return decorate
