import json

import httpx
import pytest
import respx

from infisical_mcp.client import InfisicalClient
from infisical_mcp.config import Config
from infisical_mcp.registry import ToolRegistry
from infisical_mcp.tools import privileges
from mcp.server.mcpserver import MCPServer

HOST = "https://app.infisical.com"
BASE = "/api/v2/identity-project-additional-privilege"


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
    privileges.register(registry)
    return registry


def tool(registry, name):
    return registry.handler(name)


def test_writes_require_admin_mode():
    assert make_registry(mode="write").registered_names() == ["list-identity-privileges"]


@respx.mock
async def test_listing_sends_both_required_query_parameters():
    route = respx.get(f"{HOST}{BASE}").mock(
        return_value=httpx.Response(200, json={"privileges": []})
    )
    registry = make_registry()
    await tool(registry, "list-identity-privileges")(projectId="p1", identityId="i1")

    query = route.calls[0].request.url.params
    assert query["projectId"] == "p1"
    assert query["identityId"] == "i1"


@respx.mock
async def test_a_permanent_privilege_sends_is_temporary_false():
    route = respx.post(f"{HOST}{BASE}").mock(
        return_value=httpx.Response(200, json={"privilege": {"id": "pr1"}})
    )
    registry = make_registry()
    await tool(registry, "create-identity-privilege")(
        projectId="p1",
        identityId="i1",
        slug="read-prod",
        permissions=[{"subject": "secrets", "action": "read"}],
    )

    body = json.loads(route.calls[0].request.content)
    assert body["type"] == {"isTemporary": False}
    assert body["permissions"][0]["subject"] == "secrets"


@respx.mock
async def test_a_temporary_privilege_assembles_the_full_type_object():
    route = respx.post(f"{HOST}{BASE}").mock(
        return_value=httpx.Response(200, json={"privilege": {"id": "pr1"}})
    )
    registry = make_registry()
    await tool(registry, "create-identity-privilege")(
        projectId="p1",
        identityId="i1",
        slug="break-glass",
        permissions=[{"subject": "secrets", "action": "readValue"}],
        isTemporary=True,
        temporaryRange="1h",
        temporaryAccessStartTime="2026-08-12T09:00:00Z",
    )

    body = json.loads(route.calls[0].request.content)
    assert body["type"] == {
        "isTemporary": True,
        "temporaryMode": "relative",
        "temporaryRange": "1h",
        "temporaryAccessStartTime": "2026-08-12T09:00:00Z",
    }


@respx.mock
async def test_a_temporary_privilege_without_a_range_is_rejected():
    route = respx.post(f"{HOST}{BASE}").mock(
        return_value=httpx.Response(200, json={"privilege": {"id": "pr1"}})
    )
    registry = make_registry()
    result = await tool(registry, "create-identity-privilege")(
        projectId="p1",
        identityId="i1",
        slug="bad",
        permissions=[{"subject": "secrets", "action": "read"}],
        isTemporary=True,
    )
    assert "temporaryRange" in result["error"]["message"]
    assert route.call_count == 0


@respx.mock
async def test_an_invalid_permission_is_rejected_before_the_request():
    route = respx.post(f"{HOST}{BASE}").mock(
        return_value=httpx.Response(200, json={"privilege": {"id": "pr1"}})
    )
    registry = make_registry()
    result = await tool(registry, "create-identity-privilege")(
        projectId="p1",
        identityId="i1",
        slug="bad",
        permissions=[{"subject": "secrets", "action": "rotate-secrets"}],
    )
    assert "error" in result
    assert route.call_count == 0


@respx.mock
async def test_delete_uses_the_privilege_id_path():
    route = respx.delete(f"{HOST}{BASE}/pr1").mock(
        return_value=httpx.Response(200, json={"privilege": {"id": "pr1"}})
    )
    registry = make_registry()
    await tool(registry, "delete-identity-privilege")(id="pr1")
    assert route.call_count == 1


@respx.mock
async def test_update_sends_slug_permissions_and_type():
    route = respx.patch(f"{HOST}{BASE}/pr1").mock(
        return_value=httpx.Response(200, json={"privilege": {"id": "pr1"}})
    )
    registry = make_registry()
    await tool(registry, "update-identity-privilege")(
        id="pr1",
        slug="new-slug",
        permissions=[{"subject": "secrets", "action": "read"}],
        isTemporary=False,
    )

    body = json.loads(route.calls[0].request.content)
    assert body["slug"] == "new-slug"
    assert body["permissions"][0]["subject"] == "secrets"
    assert body["type"] == {"isTemporary": False}


async def test_update_without_is_temporary_is_rejected():
    """isTemporary has no default: a caller renaming a privilege must
    restate the access window, or a prior temporary grant would be
    silently overwritten with 'permanent' by a guessed default."""
    registry = make_registry()
    with pytest.raises(TypeError):
        await tool(registry, "update-identity-privilege")(
            id="pr1",
            slug="new-slug",
            permissions=[{"subject": "secrets", "action": "read"}],
        )


@respx.mock
async def test_update_with_temporary_access_preserves_the_window_on_rename():
    """A rename (slug + permissions) combined with the existing temporary
    window must resend that window verbatim, not fall back to permanent."""
    route = respx.patch(f"{HOST}{BASE}/pr1").mock(
        return_value=httpx.Response(200, json={"privilege": {"id": "pr1"}})
    )
    registry = make_registry()
    await tool(registry, "update-identity-privilege")(
        id="pr1",
        slug="new-slug",
        permissions=[{"subject": "secrets", "action": "read"}],
        isTemporary=True,
        temporaryRange="2h",
        temporaryAccessStartTime="2026-08-12T10:00:00Z",
    )

    body = json.loads(route.calls[0].request.content)
    assert body["type"] == {
        "isTemporary": True,
        "temporaryMode": "relative",
        "temporaryRange": "2h",
        "temporaryAccessStartTime": "2026-08-12T10:00:00Z",
    }


@respx.mock
async def test_update_with_temporary_without_range_is_rejected_before_request():
    route = respx.patch(f"{HOST}{BASE}/pr1").mock(
        return_value=httpx.Response(200, json={"privilege": {"id": "pr1"}})
    )
    registry = make_registry()
    result = await tool(registry, "update-identity-privilege")(
        id="pr1",
        slug="new-slug",
        permissions=[{"subject": "secrets", "action": "read"}],
        isTemporary=True,
    )

    assert "error" in result
    assert "temporaryRange" in result["error"]["message"]
    assert route.call_count == 0


@respx.mock
async def test_update_with_invalid_permission_is_rejected_before_the_request():
    route = respx.patch(f"{HOST}{BASE}/pr1").mock(
        return_value=httpx.Response(200, json={"privilege": {"id": "pr1"}})
    )
    registry = make_registry()
    result = await tool(registry, "update-identity-privilege")(
        id="pr1",
        slug="new-slug",
        permissions=[{"subject": "secrets", "action": "rotate-secrets"}],
        isTemporary=False,
    )
    assert "error" in result
    assert route.call_count == 0


@respx.mock
async def test_temporary_privilege_without_start_time_is_rejected():
    route = respx.post(f"{HOST}{BASE}").mock(
        return_value=httpx.Response(200, json={"privilege": {"id": "pr1"}})
    )
    registry = make_registry()
    result = await tool(registry, "create-identity-privilege")(
        projectId="p1",
        identityId="i1",
        slug="bad",
        permissions=[{"subject": "secrets", "action": "read"}],
        isTemporary=True,
        temporaryRange="1h",
    )

    assert "error" in result
    assert "temporaryAccessStartTime" in result["error"]["message"]
    assert route.call_count == 0
