import json

import httpx
import respx
from mcp.server.mcpserver import MCPServer

from infisical_mcp.client import InfisicalClient
from infisical_mcp.config import Config
from infisical_mcp.registry import ToolRegistry
from infisical_mcp.tools import environments, projects

HOST = "https://app.infisical.com"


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
    projects.register(registry)
    environments.register(registry)
    return registry


def tool(registry, name):
    return registry.handler(name)


def test_destructive_project_tools_need_admin_mode():
    names = make_registry(mode="write").registered_names()
    assert "create-project" in names
    assert "create-environment" in names
    assert "update-project" not in names
    assert "delete-project" not in names
    assert "update-environment" not in names
    assert "delete-environment" not in names


@respx.mock
async def test_list_projects_passes_the_type_filter():
    route = respx.get(f"{HOST}/api/v1/projects").mock(return_value=httpx.Response(200, json={"projects": []}))
    registry = make_registry()
    await tool(registry, "list-projects")(type="secret-manager")
    assert route.calls[0].request.url.params["type"] == "secret-manager"


@respx.mock
async def test_list_projects_omits_the_filter_when_all_is_requested():
    route = respx.get(f"{HOST}/api/v1/projects").mock(return_value=httpx.Response(200, json={"projects": []}))
    registry = make_registry()
    await tool(registry, "list-projects")()
    assert "type" not in route.calls[0].request.url.params


@respx.mock
async def test_get_project_fetches_a_single_project():
    route = respx.get(f"{HOST}/api/v1/projects/p1").mock(
        return_value=httpx.Response(200, json={"project": {"id": "p1", "name": "Billing"}})
    )
    registry = make_registry()
    result = await tool(registry, "get-project")(projectId="p1")
    assert route.call_count == 1
    assert result == {"project": {"id": "p1", "name": "Billing"}}


@respx.mock
async def test_get_project_by_slug_uses_the_slug_path():
    route = respx.get(f"{HOST}/api/v1/projects/slug/my-proj").mock(
        return_value=httpx.Response(200, json={"project": {"id": "p1", "slug": "my-proj"}})
    )
    registry = make_registry()
    await tool(registry, "get-project-by-slug")(slug="my-proj")
    assert route.call_count == 1


@respx.mock
async def test_create_project_maps_description_to_the_api_field():
    route = respx.post(f"{HOST}/api/v1/projects").mock(return_value=httpx.Response(200, json={"project": {"id": "p1"}}))
    registry = make_registry()
    await tool(registry, "create-project")(projectName="Billing", type="secret-manager", description="money")
    body = json.loads(route.calls[0].request.content)
    assert body["projectName"] == "Billing"
    assert body["type"] == "secret-manager"
    assert body["projectDescription"] == "money"
    assert "slug" not in body
    assert "template" not in body
    assert "kmsKeyId" not in body


@respx.mock
async def test_update_project_sends_only_supplied_settings():
    route = respx.patch(f"{HOST}/api/v1/projects/p1").mock(
        return_value=httpx.Response(200, json={"project": {"id": "p1"}})
    )
    registry = make_registry()
    await tool(registry, "update-project")(projectId="p1", hasDeleteProtection=True)
    body = json.loads(route.calls[0].request.content)
    assert body == {"hasDeleteProtection": True}


@respx.mock
async def test_update_project_sends_audit_log_retention_and_detection_ignores():
    route = respx.patch(f"{HOST}/api/v1/projects/p1").mock(
        return_value=httpx.Response(200, json={"project": {"id": "p1"}})
    )
    registry = make_registry()
    await tool(registry, "update-project")(
        projectId="p1", auditLogsRetentionDays=90, secretDetectionIgnoreValues=["dummy"]
    )
    body = json.loads(route.calls[0].request.content)
    assert body == {"auditLogsRetentionDays": 90, "secretDetectionIgnoreValues": ["dummy"]}


def test_project_type_enums_follow_the_spec_and_keep_ssh():
    registry = make_registry(mode="read-only")
    assert "get-project-by-slug" in registry.registered_names()
    listing = registry.schema("list-projects")["properties"]["type"]["enum"]
    assert {"secret-scanning", "pam", "agent-vault", "ssh", "all"} <= set(listing)


@respx.mock
async def test_delete_project_destroys_the_project():
    route = respx.delete(f"{HOST}/api/v1/projects/p1").mock(
        return_value=httpx.Response(200, json={"project": {"id": "p1"}})
    )
    registry = make_registry()
    await tool(registry, "delete-project")(projectId="p1")
    assert route.call_count == 1


@respx.mock
async def test_list_environments_returns_only_the_environment_list():
    respx.get(f"{HOST}/api/v1/projects/p1").mock(
        return_value=httpx.Response(
            200,
            json={
                "project": {
                    "id": "p1",
                    "environments": [{"id": "e1", "name": "Prod", "slug": "prod"}],
                }
            },
        )
    )
    registry = make_registry()
    result = await tool(registry, "list-environments")(projectId="p1")
    assert result == {"environments": [{"id": "e1", "name": "Prod", "slug": "prod"}]}


@respx.mock
async def test_create_environment_posts_name_slug_and_position():
    respx.get(f"{HOST}/api/v1/projects/p1").mock(
        return_value=httpx.Response(200, json={"project": {"environments": [{"slug": "dev", "position": 1}]}})
    )
    route = respx.post(f"{HOST}/api/v1/projects/p1/environments").mock(
        return_value=httpx.Response(200, json={"environment": {"id": "e1"}})
    )
    registry = make_registry()
    await tool(registry, "create-environment")(projectId="p1", name="Staging", slug="staging", position=2)
    body = json.loads(route.calls[0].request.content)
    assert body == {"name": "Staging", "slug": "staging", "position": 2}


@respx.mock
async def test_create_environment_refuses_a_taken_position_before_creating():
    respx.get(f"{HOST}/api/v1/projects/p1").mock(
        return_value=httpx.Response(
            200,
            json={
                "project": {
                    "environments": [
                        {"slug": "dev", "position": 1},
                        {"slug": "prod", "position": 2},
                    ]
                }
            },
        )
    )
    creation = respx.post(f"{HOST}/api/v1/projects/p1/environments").mock(
        return_value=httpx.Response(200, json={"environment": {"id": "e1"}})
    )
    registry = make_registry()
    result = await tool(registry, "create-environment")(projectId="p1", name="Staging", slug="staging", position=2)

    assert "prod" in result["error"]["message"]
    assert "position=3" in result["error"]["message"]
    assert creation.call_count == 0


@respx.mock
async def test_create_environment_without_position_skips_the_lookup():
    lookup = respx.get(f"{HOST}/api/v1/projects/p1").mock(
        return_value=httpx.Response(200, json={"project": {"environments": []}})
    )
    route = respx.post(f"{HOST}/api/v1/projects/p1/environments").mock(
        return_value=httpx.Response(200, json={"environment": {"id": "e1"}})
    )
    registry = make_registry()
    await tool(registry, "create-environment")(projectId="p1", name="Staging", slug="staging")

    assert lookup.call_count == 0
    assert json.loads(route.calls[0].request.content) == {
        "name": "Staging",
        "slug": "staging",
    }


@respx.mock
async def test_update_environment_uses_the_environment_id_path():
    route = respx.patch(f"{HOST}/api/v1/projects/p1/environments/e1").mock(
        return_value=httpx.Response(200, json={"environment": {"id": "e1"}})
    )
    registry = make_registry()
    await tool(registry, "update-environment")(projectId="p1", id="e1", position=1)
    body = json.loads(route.calls[0].request.content)
    assert body == {"position": 1}


@respx.mock
async def test_delete_environment_uses_the_environment_id_path():
    route = respx.delete(f"{HOST}/api/v1/projects/p1/environments/e1").mock(
        return_value=httpx.Response(200, json={"environment": {"id": "e1"}})
    )
    registry = make_registry()
    await tool(registry, "delete-environment")(projectId="p1", id="e1")
    assert route.call_count == 1
