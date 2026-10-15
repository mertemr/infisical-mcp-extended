import httpx
import respx
from mcp.server.mcpserver import MCPServer

from infisical_mcp.client import InfisicalClient
from infisical_mcp.config import Config
from infisical_mcp.registry import ToolRegistry
from infisical_mcp.tools import environments

HOST = "https://app.infisical.com"
BASE = f"{HOST}/api/v1/projects/p1/environments"


def make_registry(mode="admin"):
    config = Config.from_env(
        {
            "INFISICAL_AUTH_METHOD": "access-token",
            "INFISICAL_TOKEN": "st.abc",
            "INFISICAL_MCP_MODE": mode,
            "INFISICAL_MCP_TOOLSETS": "core",
        }
    )
    registry = ToolRegistry(MCPServer("test"), InfisicalClient(config), config)
    environments.register(registry)
    return registry


def test_lookups_are_read_only_and_restore_needs_admin():
    assert make_registry(mode="read-only").registered_names() == [
        "list-environments",
        "get-environment",
        "get-environment-by-slug",
    ]
    assert "restore-environment" not in make_registry(mode="write").registered_names()
    assert "restore-environment" in make_registry().registered_names()


@respx.mock
async def test_lookup_by_slug_and_by_id_use_distinct_paths():
    by_slug = respx.get(f"{BASE}/slug/prod").mock(return_value=httpx.Response(200, json={"environment": {"id": "e1"}}))
    by_id = respx.get(f"{BASE}/e1").mock(return_value=httpx.Response(200, json={"environment": {"id": "e1"}}))
    registry = make_registry()

    await registry.handler("get-environment-by-slug")(projectId="p1", envSlug="prod")
    await registry.handler("get-environment")(projectId="p1", id="e1")

    assert by_slug.call_count == 1
    assert by_id.call_count == 1


@respx.mock
async def test_restore_posts_to_the_restore_path_without_a_body():
    route = respx.post(f"{BASE}/e1/restore").mock(
        return_value=httpx.Response(200, json={"message": "ok", "projectId": "p1", "environment": {"id": "e1"}})
    )
    registry = make_registry()
    await registry.handler("restore-environment")(projectId="p1", id="e1")
    assert route.calls[0].request.content == b""
