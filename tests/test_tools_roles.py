import httpx
import respx

from infisical_mcp.client import InfisicalClient
from infisical_mcp.config import Config
from infisical_mcp.registry import ToolRegistry
from infisical_mcp.tools import roles
from mcp.server.mcpserver import MCPServer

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
    roles.register(registry)
    return registry


def test_role_writes_are_absent_below_admin_mode():
    names = make_registry(mode="write").registered_names()
    assert "list-project-roles" in names
    assert "describe-permission-subjects" in names
    assert "create-project-role" not in names
    assert "update-project-role" not in names
    assert "delete-project-role" not in names


def test_all_six_tools_exist_in_admin_mode():
    names = make_registry().registered_names()
    assert set(names) == {
        "describe-permission-subjects",
        "list-project-roles",
        "get-project-role",
        "create-project-role",
        "update-project-role",
        "delete-project-role",
    }


async def test_describe_permission_subjects_needs_no_network():
    registry = make_registry()
    result = await registry.handler("describe-permission-subjects")(subject="secrets")
    assert "readValue" in result["subjects"]["secrets"]["actions"]


@respx.mock
async def test_create_project_role_posts_validated_permissions():
    route = respx.post(f"{HOST}/api/v1/projects/p1/roles").mock(
        return_value=httpx.Response(200, json={"role": {"id": "r1"}})
    )
    registry = make_registry()
    fn = registry.handler("create-project-role")
    result = await fn(
        projectId="p1",
        slug="prod-reader",
        name="Prod Reader",
        permissions=[
            {
                "subject": "secrets",
                "action": ["read", "readValue"],
                "conditions": {"environment": {"$eq": "prod"}},
            }
        ],
    )

    assert result == {"role": {"id": "r1"}}
    sent = route.calls[0].request
    assert b'"slug": "prod-reader"' in sent.content or b'"slug":"prod-reader"' in sent.content
    assert b"readValue" in sent.content


async def test_create_project_role_rejects_an_action_from_another_subject():
    registry = make_registry()
    fn = registry.handler("create-project-role")
    result = await fn(
        projectId="p1",
        slug="bad",
        name="Bad",
        permissions=[{"subject": "secrets", "action": "sync-secrets"}],
    )
    assert "error" in result


async def test_create_project_role_rejects_a_condition_on_a_bare_subject():
    registry = make_registry()
    fn = registry.handler("create-project-role")
    result = await fn(
        projectId="p1",
        slug="bad",
        name="Bad",
        permissions=[
            {"subject": "role", "action": "read", "conditions": {"environment": "prod"}}
        ],
    )
    assert "error" in result


@respx.mock
async def test_get_project_role_uses_the_slug_endpoint():
    route = respx.get(f"{HOST}/api/v1/projects/p1/roles/slug/prod-reader").mock(
        return_value=httpx.Response(200, json={"role": {"slug": "prod-reader"}})
    )
    registry = make_registry()
    fn = registry.handler("get-project-role")
    assert await fn(projectId="p1", roleSlug="prod-reader") == {
        "role": {"slug": "prod-reader"}
    }
    assert route.call_count == 1


@respx.mock
async def test_update_project_role_patches_only_supplied_fields():
    route = respx.patch(f"{HOST}/api/v1/projects/p1/roles/r1").mock(
        return_value=httpx.Response(200, json={"role": {"id": "r1"}})
    )
    registry = make_registry()
    fn = registry.handler("update-project-role")
    await fn(projectId="p1", roleId="r1", name="Renamed")

    body = route.calls[0].request.content
    assert b"Renamed" in body
    assert b"permissions" not in body


@respx.mock
async def test_delete_project_role_returns_the_api_payload():
    respx.delete(f"{HOST}/api/v1/projects/p1/roles/r1").mock(
        return_value=httpx.Response(200, json={"role": {"id": "r1"}})
    )
    registry = make_registry()
    fn = registry.handler("delete-project-role")
    assert await fn(projectId="p1", roleId="r1") == {"role": {"id": "r1"}}


@respx.mock
async def test_api_errors_surface_as_error_payloads():
    respx.get(f"{HOST}/api/v1/projects/p1/roles").mock(
        return_value=httpx.Response(403, json={"message": "forbidden"})
    )
    registry = make_registry()
    fn = registry.handler("list-project-roles")
    assert (await fn(projectId="p1"))["error"]["status"] == 403
