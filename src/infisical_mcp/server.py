"""Entry point: build the server from the environment and serve it over stdio."""

from __future__ import annotations

import os
import sys

from mcp.server.mcpserver import MCPServer

from .client import InfisicalClient
from .config import Config, ConfigError
from .registry import ToolRegistry
from .tools import TOOL_MODULES


def build_registry(config: Config, client: InfisicalClient) -> ToolRegistry:
    registry = ToolRegistry(MCPServer("Infisical"), client, config)
    for module in TOOL_MODULES:
        module.register(registry)
    return registry


def main() -> None:
    try:
        config = Config.from_env(os.environ)
    except ConfigError as exc:
        print(f"Infisical MCP configuration error: {exc}", file=sys.stderr)
        raise SystemExit(2) from None

    registry = build_registry(config, InfisicalClient(config))
    print(
        f"Infisical MCP running on stdio — mode={config.mode}, "
        f"toolsets={','.join(sorted(config.toolsets))}, "
        f"tools={len(registry.registered_names())}",
        file=sys.stderr,
    )
    registry.mcp.run()


if __name__ == "__main__":
    main()
