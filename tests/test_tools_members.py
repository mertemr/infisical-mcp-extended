import httpx
import respx

from infisical_mcp.client import InfisicalClient
from infisical_mcp.config import Config
from infisical_mcp.registry import ToolRegistry
from infisical_mcp.tools import members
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
    members.register(registry)
    return registry


def tool(registry, name):
    return registry.handler(name)


def test_only_listing_is_available_below_admin_mode():
    names = make_registry(mode="write").registered_names()
    assert names == ["list-project-members"]


@respx.mock
async def test_listing_users_hits_the_membership_endpoint():
    route = respx.get(f"{HOST}/api/v1/projects/p1/memberships").mock(
        return_value=httpx.Response(200, json={"memberships": []})
    )
    registry = make_registry()
    assert await tool(registry, "list-project-members")(projectId="p1", type="user") == {
        "memberships": []
    }
    assert route.call_count == 1


@respx.mock
async def test_listing_identities_hits_the_identity_endpoint():
    route = respx.get(f"{HOST}/api/v1/projects/p1/memberships/identities").mock(
        return_value=httpx.Response(200, json={"identityMemberships": []})
    )
    registry = make_registry()
    await tool(registry, "list-project-members")(projectId="p1", type="identity")
    assert route.call_count == 1


@respx.mock
async def test_listing_groups_hits_the_group_endpoint():
    route = respx.get(f"{HOST}/api/v1/projects/p1/memberships/groups").mock(
        return_value=httpx.Response(200, json={"groupMemberships": []})
    )
    registry = make_registry()
    await tool(registry, "list-project-members")(projectId="p1", type="group")
    assert route.call_count == 1


@respx.mock
async def test_adding_an_identity_posts_roles_to_the_identity_path():
    route = respx.post(f"{HOST}/api/v1/projects/p1/memberships/identities/i1").mock(
        return_value=httpx.Response(200, json={"identityMembership": {}})
    )
    registry = make_registry()
    await tool(registry, "add-project-member")(
        projectId="p1", type="identity", memberId="i1", roles=[{"role": "viewer"}]
    )
    assert b"viewer" in route.calls[0].request.content


@respx.mock
async def test_adding_a_user_posts_emails_and_role_slugs():
    route = respx.post(f"{HOST}/api/v1/projects/p1/memberships").mock(
        return_value=httpx.Response(200, json={"memberships": []})
    )
    registry = make_registry()
    await tool(registry, "add-project-member")(
        projectId="p1", type="user", emails=["a@b.com"], roleSlugs=["member"]
    )
    body = route.calls[0].request.content
    assert b"a@b.com" in body and b"member" in body


async def test_adding_a_user_without_emails_or_usernames_is_rejected():
    registry = make_registry()
    result = await tool(registry, "add-project-member")(projectId="p1", type="user")
    assert "emails" in result["error"]["message"]


async def test_adding_an_identity_without_a_member_id_is_rejected():
    registry = make_registry()
    result = await tool(registry, "add-project-member")(
        projectId="p1", type="identity", roles=[{"role": "viewer"}]
    )
    assert "memberId" in result["error"]["message"]


@respx.mock
async def test_a_temporary_role_assignment_is_sent_verbatim():
    route = respx.patch(f"{HOST}/api/v1/projects/p1/memberships/identities/i1").mock(
        return_value=httpx.Response(200, json={"roles": []})
    )
    registry = make_registry()
    await tool(registry, "update-project-member-roles")(
        projectId="p1",
        type="identity",
        memberId="i1",
        roles=[
            {
                "role": "admin",
                "isTemporary": True,
                "temporaryMode": "relative",
                "temporaryRange": "1h",
                "temporaryAccessStartTime": "2026-08-12T09:00:00Z",
            }
        ],
    )
    body = route.calls[0].request.content
    assert b"temporaryRange" in body and b"1h" in body


@respx.mock
async def test_updating_a_user_membership_roles_uses_the_membership_path():
    route = respx.patch(f"{HOST}/api/v1/projects/p1/memberships/m1").mock(
        return_value=httpx.Response(200, json={"roles": []})
    )
    registry = make_registry()
    await tool(registry, "update-project-member-roles")(
        projectId="p1", type="user", memberId="m1", roles=[{"role": "admin"}]
    )
    assert b"admin" in route.calls[0].request.content
    assert route.call_count == 1


@respx.mock
async def test_removing_a_user_sends_emails_in_the_body():
    route = respx.delete(f"{HOST}/api/v1/projects/p1/memberships").mock(
        return_value=httpx.Response(200, json={"memberships": []})
    )
    registry = make_registry()
    await tool(registry, "remove-project-member")(
        projectId="p1", type="user", emails=["a@b.com"]
    )
    assert b"a@b.com" in route.calls[0].request.content


@respx.mock
async def test_removing_a_group_uses_the_group_path():
    route = respx.delete(f"{HOST}/api/v1/projects/p1/memberships/groups/g1").mock(
        return_value=httpx.Response(200, json={"groupMembership": {}})
    )
    registry = make_registry()
    await tool(registry, "remove-project-member")(projectId="p1", type="group", memberId="g1")
    assert route.call_count == 1


@respx.mock
async def test_the_legacy_invite_tool_still_works():
    route = respx.post(f"{HOST}/api/v1/projects/p1/memberships").mock(
        return_value=httpx.Response(200, json={"memberships": []})
    )
    registry = make_registry()
    await tool(registry, "invite-members-to-project")(
        projectId="p1", emails=["a@b.com"], roleSlugs=["member"]
    )
    assert route.call_count == 1
