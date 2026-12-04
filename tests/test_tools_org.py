import json

import httpx
import respx
from mcp.server.mcpserver import MCPServer

from infisical_mcp.client import InfisicalClient
from infisical_mcp.config import Config
from infisical_mcp.registry import ToolRegistry
from infisical_mcp.tools import org
from infisical_mcp.tools.members import RoleAssignment

HOST = "https://app.infisical.com"
ROLES = "/api/v1/organization/roles"

READ_TOOLS = {
    "describe-org-permission-subjects",
    "list-org-roles",
    "get-org-role",
    "get-org-role-by-slug",
    "list-org-members",
    "list-org-identity-memberships",
    "list-groups",
    "get-group",
    "list-group-members",
    "list-group-projects",
    "list-org-group-memberships",
}


def make_registry(mode="admin"):
    config = Config.from_env(
        {
            "INFISICAL_AUTH_METHOD": "access-token",
            "INFISICAL_TOKEN": "st.abc",
            "INFISICAL_MCP_MODE": mode,
            "INFISICAL_MCP_TOOLSETS": "org",
        }
    )
    registry = ToolRegistry(MCPServer("test"), InfisicalClient(config), config)
    org.register(registry)
    return registry


def tool(registry, name):
    return registry.handler(name)


def test_every_write_requires_admin_mode():
    assert set(make_registry(mode="read-only").registered_names()) == READ_TOOLS
    assert set(make_registry(mode="write").registered_names()) == READ_TOOLS
    assert len(make_registry().registered_names()) == 24


async def test_describe_uses_the_org_catalog():
    described = await tool(make_registry(), "describe-org-permission-subjects")()
    assert "grant-privileges" in described["subjects"]["member"]["actions"]
    assert "secrets" not in described["subjects"]


@respx.mock
async def test_create_role_validates_against_the_org_catalog():
    route = respx.post(f"{HOST}{ROLES}").mock(return_value=httpx.Response(200, json={"role": {"id": "r1"}}))
    await tool(make_registry(), "create-org-role")(
        slug="auditor",
        name="Auditor",
        permissions=[{"subject": "audit-logs", "action": "read"}],
    )

    body = json.loads(route.calls[0].request.content)
    assert body == {"slug": "auditor", "name": "Auditor", "permissions": [{"subject": "audit-logs", "action": "read"}]}


@respx.mock
async def test_a_project_only_subject_is_rejected_before_the_request():
    route = respx.post(f"{HOST}{ROLES}").mock(return_value=httpx.Response(200, json={"role": {"id": "r1"}}))
    result = await tool(make_registry(), "create-org-role")(
        slug="bad",
        name="Bad",
        permissions=[{"subject": "secrets", "action": "readValue"}],
    )
    assert "describe-org-permission-subjects" in result["error"]["message"]
    assert route.call_count == 0


@respx.mock
async def test_update_role_without_permissions_leaves_them_out():
    route = respx.patch(f"{HOST}{ROLES}/r1").mock(return_value=httpx.Response(200, json={"role": {"id": "r1"}}))
    await tool(make_registry(), "update-org-role")(roleId="r1", name="Renamed")

    assert json.loads(route.calls[0].request.content) == {"name": "Renamed"}


@respx.mock
async def test_update_role_with_invalid_permissions_is_rejected_before_the_request():
    route = respx.patch(f"{HOST}{ROLES}/r1").mock(return_value=httpx.Response(200, json={"role": {"id": "r1"}}))
    result = await tool(make_registry(), "update-org-role")(
        roleId="r1",
        permissions=[{"subject": "member", "action": "readValue"}],
    )
    assert "error" in result
    assert route.call_count == 0


@respx.mock
async def test_update_member_sends_role_and_active_state():
    route = respx.patch(f"{HOST}/api/v2/organizations/o1/memberships/m1").mock(
        return_value=httpx.Response(200, json={"membership": {"id": "m1"}})
    )
    await tool(make_registry(), "update-org-member")(organizationId="o1", membershipId="m1", isActive=False)

    assert json.loads(route.calls[0].request.content) == {"isActive": False}


@respx.mock
async def test_list_groups_wraps_the_bare_array():
    respx.get(f"{HOST}/api/v1/groups").mock(return_value=httpx.Response(200, json=[{"id": "g1"}]))
    assert await tool(make_registry(), "list-groups")() == {"groups": [{"id": "g1"}]}


@respx.mock
async def test_group_projects_lists_only_assigned_projects():
    route = respx.get(f"{HOST}/api/v1/groups/g1/projects").mock(
        return_value=httpx.Response(200, json={"projects": [], "totalCount": 0})
    )
    await tool(make_registry(), "list-group-projects")(groupId="g1", limit=100)

    query = route.calls[0].request.url.params
    assert query["filter"] == "assignedProjects"
    assert query["limit"] == "100"
    assert "offset" not in query


@respx.mock
async def test_group_membership_changes_route_by_principal():
    user = respx.post(f"{HOST}/api/v1/groups/g1/users/alice").mock(return_value=httpx.Response(200, json={}))
    identity = respx.delete(f"{HOST}/api/v1/groups/g1/machine-identities/i1").mock(
        return_value=httpx.Response(200, json={"id": "i1"})
    )
    registry = make_registry()
    await tool(registry, "add-group-user")(groupId="g1", username="alice")
    await tool(registry, "remove-group-identity")(groupId="g1", identityId="i1")

    assert user.call_count == 1
    assert identity.call_count == 1


@respx.mock
async def test_org_group_roles_send_the_full_temporary_grant():
    route = respx.patch(f"{HOST}/api/v1/organizations/memberships/groups/g1").mock(
        return_value=httpx.Response(200, json={"groupMembership": {"id": "gm1"}})
    )
    await tool(make_registry(), "update-org-group-membership-roles")(
        groupId="g1",
        roles=[
            RoleAssignment(role="member"),
            RoleAssignment(
                role="admin",
                isTemporary=True,
                temporaryMode="relative",
                temporaryRange="1h",
                temporaryAccessStartTime="2026-10-15T09:00:00Z",
            ),
        ],
    )

    assert json.loads(route.calls[0].request.content)["roles"] == [
        {"role": "member"},
        {
            "role": "admin",
            "isTemporary": True,
            "temporaryMode": "relative",
            "temporaryRange": "1h",
            "temporaryAccessStartTime": "2026-10-15T09:00:00Z",
        },
    ]
