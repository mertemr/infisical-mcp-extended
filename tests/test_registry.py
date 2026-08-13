import pytest

from infisical_mcp.client import InfisicalClient, InfisicalError
from infisical_mcp.config import Config
from infisical_mcp.registry import ToolRegistry
from mcp.server.mcpserver import MCPServer


def make_registry(**overrides):
    env = {"INFISICAL_AUTH_METHOD": "access-token", "INFISICAL_TOKEN": "st.abc"}
    env.update(overrides)
    config = Config.from_env(env)
    return ToolRegistry(MCPServer("test"), InfisicalClient(config), config)


def test_a_tool_above_the_current_mode_is_not_registered():
    registry = make_registry(INFISICAL_MCP_MODE="write", INFISICAL_MCP_TOOLSETS="core")

    @registry.tool(
        name="danger",
        toolset="core",
        min_mode="admin",
        endpoints=(("DELETE", "/api/v1/x"),),
    )
    async def danger():
        return {}

    assert "danger" not in registry.registered_names()


def test_a_tool_in_a_disabled_toolset_is_not_registered():
    registry = make_registry(INFISICAL_MCP_TOOLSETS="core")

    @registry.tool(name="sync-thing", toolset="syncs", min_mode="read-only")
    async def sync_thing():
        return {}

    assert "sync-thing" not in registry.registered_names()


def test_an_enabled_tool_is_registered():
    registry = make_registry(INFISICAL_MCP_MODE="admin", INFISICAL_MCP_TOOLSETS="core")

    @registry.tool(name="list-things", toolset="core", min_mode="read-only")
    async def list_things():
        return {}

    assert "list-things" in registry.registered_names()


def test_every_declared_tool_is_recorded_even_when_not_registered():
    registry = make_registry(INFISICAL_MCP_MODE="read-only", INFISICAL_MCP_TOOLSETS="core")

    @registry.tool(
        name="danger",
        toolset="core",
        min_mode="admin",
        endpoints=(("DELETE", "/api/v1/x"),),
    )
    async def danger():
        return {}

    spec = next(s for s in registry.specs if s.name == "danger")
    assert spec.endpoints == (("DELETE", "/api/v1/x"),)


async def test_infisical_errors_become_error_payloads():
    registry = make_registry(INFISICAL_MCP_MODE="admin")

    @registry.tool(name="boom", toolset="core", min_mode="read-only")
    async def boom():
        raise InfisicalError(403, "forbidden", "req-1")

    assert await boom() == {
        "error": {"status": 403, "message": "forbidden", "requestId": "req-1"}
    }


async def test_value_errors_become_error_payloads():
    registry = make_registry(INFISICAL_MCP_MODE="admin")

    @registry.tool(name="bad-input", toolset="core", min_mode="read-only")
    async def bad_input():
        raise ValueError("Path must start with '/api/'")

    result = await bad_input()
    assert result == {
        "error": {"status": 0, "message": "Path must start with '/api/'", "requestId": None}
    }


def test_duplicate_tool_names_are_rejected():
    registry = make_registry(INFISICAL_MCP_MODE="admin")

    @registry.tool(name="dupe", toolset="core", min_mode="read-only")
    async def first():
        return {}

    with pytest.raises(ValueError, match="dupe"):

        @registry.tool(name="dupe", toolset="core", min_mode="read-only")
        async def second():
            return {}


async def test_handler_and_schema_are_reachable_for_a_registered_tool():
    registry = make_registry(INFISICAL_MCP_MODE="admin", INFISICAL_MCP_TOOLSETS="core")

    @registry.tool(name="get-thing", toolset="core", min_mode="read-only")
    async def get_thing(thingId: str) -> dict:
        """Get a thing."""
        return {"id": thingId}

    assert await registry.handler("get-thing")(thingId="t1") == {"id": "t1"}
    assert registry.schema("get-thing")["required"] == ["thingId"]


def test_an_unregistered_name_says_why_it_is_missing():
    """AttributeError from a private None told the reader nothing useful."""
    registry = make_registry(INFISICAL_MCP_MODE="write", INFISICAL_MCP_TOOLSETS="core")

    @registry.tool(name="gated", toolset="core", min_mode="admin")
    async def gated():
        return {}

    with pytest.raises(LookupError, match="declared but not registered"):
        registry.handler("gated")

    with pytest.raises(LookupError, match="not declared by any tool module"):
        registry.schema("never-existed")
