import json

import httpx
import respx

from infisical_mcp.client import InfisicalClient
from infisical_mcp.config import Config
from infisical_mcp.registry import ToolRegistry
from infisical_mcp.tools import syncs
from mcp.server.mcpserver import MCPServer

HOST = "https://app.infisical.com"


def make_registry(mode="admin"):
    config = Config.from_env(
        {
            "INFISICAL_AUTH_METHOD": "access-token",
            "INFISICAL_TOKEN": "st.abc",
            "INFISICAL_MCP_MODE": mode,
            "INFISICAL_MCP_TOOLSETS": "syncs",
        }
    )
    registry = ToolRegistry(MCPServer("test"), InfisicalClient(config), config)
    syncs.register(registry)
    return registry


def tool(registry, name):
    return registry.handler(name)


def test_deleting_a_sync_requires_admin_mode():
    names = make_registry(mode="write").registered_names()
    assert "create-secret-sync" in names
    assert "trigger-secret-sync" in names
    assert "delete-secret-sync" not in names


@respx.mock
async def test_list_secret_syncs_interpolates_the_destination():
    route = respx.get(f"{HOST}/api/v1/secret-syncs/github").mock(
        return_value=httpx.Response(200, json={"secretSyncs": []})
    )
    registry = make_registry()
    await tool(registry, "list-secret-syncs")(destination="github", projectId="p1")
    assert route.call_count == 1
    assert route.calls[0].request.url.params["projectId"] == "p1"


@respx.mock
async def test_create_secret_sync_passes_config_objects_through():
    route = respx.post(f"{HOST}/api/v1/secret-syncs/github").mock(
        return_value=httpx.Response(200, json={"secretSync": {"id": "s1"}})
    )
    registry = make_registry()
    await tool(registry, "create-secret-sync")(
        destination="github",
        name="prod-to-gh",
        projectId="p1",
        connectionId="c1",
        environment="prod",
        secretPath="/",
        syncOptions={"initialSyncBehavior": "overwrite-destination"},
        destinationConfig={"scope": "repository", "owner": "acme", "repo": "api"},
    )
    body = json.loads(route.calls[0].request.content)
    assert body["destinationConfig"]["repo"] == "api"
    assert body["syncOptions"]["initialSyncBehavior"] == "overwrite-destination"


@respx.mock
async def test_trigger_sync_hits_the_sync_secrets_endpoint():
    route = respx.post(f"{HOST}/api/v1/secret-syncs/github/s1/sync-secrets").mock(
        return_value=httpx.Response(200, json={"secretSync": {}})
    )
    registry = make_registry()
    await tool(registry, "trigger-secret-sync")(
        destination="github", syncId="s1", action="sync"
    )
    assert route.call_count == 1


@respx.mock
async def test_trigger_import_hits_the_import_secrets_endpoint():
    route = respx.post(f"{HOST}/api/v1/secret-syncs/github/s1/import-secrets").mock(
        return_value=httpx.Response(200, json={"secretSync": {}})
    )
    registry = make_registry()
    await tool(registry, "trigger-secret-sync")(
        destination="github", syncId="s1", action="import"
    )
    assert route.call_count == 1


@respx.mock
async def test_trigger_remove_hits_the_remove_secrets_endpoint():
    route = respx.post(f"{HOST}/api/v1/secret-syncs/github/s1/remove-secrets").mock(
        return_value=httpx.Response(200, json={"secretSync": {}})
    )
    registry = make_registry()
    await tool(registry, "trigger-secret-sync")(
        destination="github", syncId="s1", action="remove"
    )
    assert route.call_count == 1


@respx.mock
async def test_trigger_remove_is_refused_at_write_mode():
    route = respx.route(host="app.infisical.com")
    registry = make_registry(mode="write")
    result = await tool(registry, "trigger-secret-sync")(
        destination="github", syncId="s1", action="remove"
    )
    assert "admin" in result["error"]["message"]
    assert route.call_count == 0


@respx.mock
async def test_trigger_remove_succeeds_at_admin_mode():
    route = respx.post(f"{HOST}/api/v1/secret-syncs/github/s1/remove-secrets").mock(
        return_value=httpx.Response(200, json={"secretSync": {}})
    )
    registry = make_registry(mode="admin")
    result = await tool(registry, "trigger-secret-sync")(
        destination="github", syncId="s1", action="remove"
    )
    assert "error" not in result
    assert route.call_count == 1


@respx.mock
async def test_list_sync_options_needs_no_destination():
    route = respx.get(f"{HOST}/api/v1/secret-syncs/options").mock(
        return_value=httpx.Response(200, json={"secretSyncOptions": []})
    )
    registry = make_registry()
    await tool(registry, "list-sync-options")()
    assert route.call_count == 1


@respx.mock
async def test_list_app_connections_is_available():
    route = respx.get(f"{HOST}/api/v1/app-connections").mock(
        return_value=httpx.Response(200, json={"appConnections": []})
    )
    registry = make_registry()
    await tool(registry, "list-app-connections")()
    assert route.call_count == 1


@respx.mock
async def test_get_secret_sync_includes_sync_id_in_path():
    route = respx.get(f"{HOST}/api/v1/secret-syncs/github/s1").mock(
        return_value=httpx.Response(200, json={"secretSync": {"id": "s1"}})
    )
    registry = make_registry()
    await tool(registry, "get-secret-sync")(destination="github", syncId="s1")
    assert route.call_count == 1


@respx.mock
async def test_update_secret_sync_sends_partial_updates():
    route = respx.patch(f"{HOST}/api/v1/secret-syncs/github/s1").mock(
        return_value=httpx.Response(200, json={"secretSync": {"id": "s1"}})
    )
    registry = make_registry()
    await tool(registry, "update-secret-sync")(
        destination="github", syncId="s1", name="updated-name"
    )
    body = json.loads(route.calls[0].request.content)
    assert body["name"] == "updated-name"
    assert route.call_count == 1


@respx.mock
async def test_list_app_connection_options_is_available():
    route = respx.get(f"{HOST}/api/v1/app-connections/options").mock(
        return_value=httpx.Response(200, json={"appConnectionOptions": []})
    )
    registry = make_registry()
    await tool(registry, "list-app-connection-options")()
    assert route.call_count == 1


@respx.mock
async def test_delete_secret_sync_sends_delete_request():
    route = respx.delete(f"{HOST}/api/v1/secret-syncs/github/s1").mock(
        return_value=httpx.Response(200, json={})
    )
    registry = make_registry()
    await tool(registry, "delete-secret-sync")(destination="github", syncId="s1")
    assert route.call_count == 1
