import httpx
import respx

from infisical_mcp.client import InfisicalClient
from infisical_mcp.config import Config
from infisical_mcp.registry import ToolRegistry
from infisical_mcp.tools import governance
from mcp.server.mcpserver import MCPServer

HOST = "https://app.infisical.com"


def make_registry(mode="admin"):
    config = Config.from_env(
        {
            "INFISICAL_AUTH_METHOD": "access-token",
            "INFISICAL_TOKEN": "st.abc",
            "INFISICAL_MCP_MODE": mode,
            "INFISICAL_MCP_TOOLSETS": "governance",
        }
    )
    registry = ToolRegistry(MCPServer("test"), InfisicalClient(config), config)
    governance.register(registry)
    return registry


def tool(registry, name):
    return registry.handler(name)


def test_template_writes_require_admin_mode():
    names = set(make_registry(mode="write").registered_names())
    assert names == {"get-audit-logs", "list-project-templates", "get-project-template"}


@respx.mock
async def test_audit_logs_pass_filters_as_query_parameters():
    route = respx.get(f"{HOST}/api/v1/organization/audit-logs").mock(
        return_value=httpx.Response(200, json={"auditLogs": []})
    )
    registry = make_registry()
    await tool(registry, "get-audit-logs")(
        projectId="p1", eventType="create-secret", limit=50
    )

    query = route.calls[0].request.url.params
    assert query["projectId"] == "p1"
    assert query["eventType"] == "create-secret"
    assert query["limit"] == "50"


@respx.mock
async def test_audit_logs_default_to_a_bounded_page():
    route = respx.get(f"{HOST}/api/v1/organization/audit-logs").mock(
        return_value=httpx.Response(200, json={"auditLogs": []})
    )
    registry = make_registry()
    await tool(registry, "get-audit-logs")()
    assert route.calls[0].request.url.params["limit"] == "20"


@respx.mock
async def test_create_project_template_sends_name_and_type():
    route = respx.post(f"{HOST}/api/v1/project-templates").mock(
        return_value=httpx.Response(200, json={"projectTemplate": {"id": "t1"}})
    )
    registry = make_registry()
    await tool(registry, "create-project-template")(name="Standard", type="secret-manager")
    body = route.calls[0].request.content
    assert b"Standard" in body and b"secret-manager" in body


@respx.mock
async def test_delete_project_template_uses_the_template_id_path():
    route = respx.delete(f"{HOST}/api/v1/project-templates/t1").mock(
        return_value=httpx.Response(200, json={"projectTemplate": {}})
    )
    registry = make_registry()
    await tool(registry, "delete-project-template")(templateId="t1")
    assert route.call_count == 1


@respx.mock
async def test_list_project_templates():
    route = respx.get(f"{HOST}/api/v1/project-templates").mock(
        return_value=httpx.Response(200, json={"projectTemplates": []})
    )
    registry = make_registry()
    await tool(registry, "list-project-templates")()
    assert route.call_count == 1


@respx.mock
async def test_get_project_template():
    route = respx.get(f"{HOST}/api/v1/project-templates/t1").mock(
        return_value=httpx.Response(200, json={"projectTemplate": {"id": "t1"}})
    )
    registry = make_registry()
    await tool(registry, "get-project-template")(templateId="t1")
    assert route.calls[0].request.url.path == "/api/v1/project-templates/t1"


@respx.mock
async def test_update_project_template():
    route = respx.patch(f"{HOST}/api/v1/project-templates/t1").mock(
        return_value=httpx.Response(200, json={"projectTemplate": {"id": "t1"}})
    )
    registry = make_registry()
    await tool(registry, "update-project-template")(templateId="t1", name="Updated")
    body = route.calls[0].request.content
    assert b"Updated" in body
