import httpx
import respx

from infisical_mcp.client import InfisicalClient
from infisical_mcp.config import Config
from infisical_mcp.registry import ToolRegistry
from infisical_mcp.tools import raw
from mcp.server.mcpserver import MCPServer

HOST = "https://app.infisical.com"


def make_registry(mode="write"):
    config = Config.from_env(
        {
            "INFISICAL_AUTH_METHOD": "access-token",
            "INFISICAL_TOKEN": "st.abc",
            "INFISICAL_MCP_MODE": mode,
            "INFISICAL_MCP_TOOLSETS": "core",
        }
    )
    registry = ToolRegistry(MCPServer("test"), InfisicalClient(config), config)
    raw.register(registry)
    return registry


def call(registry):
    return registry.handler("infisical-api-request")


@respx.mock
async def test_a_get_request_is_forwarded():
    route = respx.get(f"{HOST}/api/v1/organization/roles").mock(
        return_value=httpx.Response(200, json={"roles": []})
    )
    assert await call(make_registry())(method="GET", path="/api/v1/organization/roles") == {
        "roles": []
    }
    assert route.call_count == 1


@respx.mock
async def test_read_only_mode_allows_get():
    respx.get(f"{HOST}/api/v1/organization/roles").mock(
        return_value=httpx.Response(200, json={"roles": []})
    )
    result = await call(make_registry(mode="read-only"))(
        method="GET", path="/api/v1/organization/roles"
    )
    assert result == {"roles": []}


@respx.mock
async def test_read_only_mode_refuses_mutations():
    route = respx.route(host="app.infisical.com")
    result = await call(make_registry(mode="read-only"))(
        method="DELETE", path="/api/v1/organization/roles/r1"
    )
    assert "admin" in result["error"]["message"]
    assert route.call_count == 0


@respx.mock
async def test_write_mode_refuses_mutations():
    route = respx.route(host="app.infisical.com")
    result = await call(make_registry(mode="write"))(
        method="DELETE", path="/api/v1/organization/roles/r1"
    )
    assert "admin" in result["error"]["message"]
    assert route.call_count == 0


@respx.mock
async def test_admin_mode_allows_mutations():
    route = respx.delete(f"{HOST}/api/v1/organization/roles/r1").mock(
        return_value=httpx.Response(200, json={"ok": True})
    )
    result = await call(make_registry(mode="admin"))(
        method="DELETE", path="/api/v1/organization/roles/r1"
    )
    assert result == {"ok": True}
    assert route.call_count == 1


@respx.mock
async def test_paths_outside_the_api_namespace_are_refused():
    route = respx.route(host="app.infisical.com")
    result = await call(make_registry())(method="GET", path="/etc/passwd")
    assert "/api/" in result["error"]["message"]
    assert route.call_count == 0


@respx.mock
async def test_absolute_urls_are_refused():
    route = respx.route(host="app.infisical.com")
    result = await call(make_registry())(
        method="GET", path="https://evil.example.com/api/v1/x"
    )
    assert "error" in result
    assert route.call_count == 0


@respx.mock
async def test_traversal_is_refused():
    route = respx.route(host="app.infisical.com")
    result = await call(make_registry())(method="GET", path="/api/v1/../../etc/passwd")
    assert "error" in result
    assert route.call_count == 0


@respx.mock
async def test_an_unknown_method_is_refused():
    route = respx.route(host="app.infisical.com")
    result = await call(make_registry())(method="TRACE", path="/api/v1/projects")
    assert "TRACE" in result["error"]["message"]
    assert route.call_count == 0
