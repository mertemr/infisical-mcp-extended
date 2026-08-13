"""Tool declaration, privilege filtering and uniform error handling."""

from __future__ import annotations

import functools
import inspect
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from mcp.server.mcpserver import MCPServer

from .client import InfisicalClient, InfisicalError
from .config import Config, Mode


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


class ToolRegistry:
    def __init__(self, mcp: MCPServer, client: InfisicalClient, config: Config) -> None:
        self.mcp = mcp
        self.client = client
        self.config = config
        self.specs: list[ToolSpec] = []
        self._registered: list[str] = []

    def registered_names(self) -> list[str]:
        return list(self._registered)

    def handler(self, name: str) -> Callable[..., Any]:
        """The registered handler for a tool, for tests and the contract check."""
        return self.mcp._tool_manager.get_tool(name).fn

    def schema(self, name: str) -> dict[str, Any]:
        """The tool's generated JSON Schema for its arguments."""
        return self.mcp._tool_manager.get_tool(name).parameters

    def tool(
        self,
        *,
        name: str,
        toolset: str,
        min_mode: Mode,
        endpoints: tuple[tuple[str, str], ...] = (),
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        """Declare a tool. Registers it only when the config permits."""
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
                    return {"error": {"status": 0, "message": str(exc), "requestId": None}}

            if self.config.is_enabled(toolset, min_mode):
                self.mcp.add_tool(
                    wrapper, name=name, description=inspect.getdoc(fn) or name
                )
                self._registered.append(name)
            return wrapper

        return decorate
