"""Tool annotations are what let a client group tools by permission.

Without them every tool lands in one undifferentiated bucket in the client's
permission UI, so a listing and a deletion look alike. These tests pin the
mapping between this server's mode tiers and the MCP annotation hints.
"""

from infisical_mcp.client import InfisicalClient
from infisical_mcp.config import Config
from infisical_mcp.registry import build_annotations
from infisical_mcp.server import build_registry


def full_registry():
    config = Config.from_env(
        {
            "INFISICAL_AUTH_METHOD": "access-token",
            "INFISICAL_TOKEN": "st.abc",
            "INFISICAL_MCP_MODE": "admin",
            "INFISICAL_MCP_TOOLSETS": "core,secrets,syncs,governance",
        }
    )
    return build_registry(config, InfisicalClient(config))


async def annotations_by_name():
    """Annotations as the client actually receives them, via list_tools().

    pytest-asyncio runs in auto mode, so this awaits directly rather than spinning
    up its own event loop per call.
    """
    registry = full_registry()
    tools = await registry.mcp.list_tools()
    return {tool.name: tool.annotations for tool in tools}


def test_a_get_only_tool_is_marked_read_only():
    ann = build_annotations("list-projects", "read-only", (("GET", "/api/v1/projects"),))
    assert ann.read_only_hint is True
    assert ann.destructive_hint is False


def test_a_delete_tool_is_marked_destructive():
    ann = build_annotations(
        "delete-project", "admin", (("DELETE", "/api/v1/projects/{projectId}"),)
    )
    assert ann.read_only_hint is False
    assert ann.destructive_hint is True


def test_an_admin_tool_is_destructive_even_without_a_delete():
    """Granting access belongs in the same highest-caution bucket as deleting."""
    ann = build_annotations(
        "create-project-role", "admin", (("POST", "/api/v1/projects/{projectId}/roles"),)
    )
    assert ann.destructive_hint is True


def test_a_plain_write_tool_is_neither_read_only_nor_destructive():
    ann = build_annotations(
        "create-secret", "write", (("POST", "/api/v4/secrets/{secretName}"),)
    )
    assert ann.read_only_hint is False
    assert ann.destructive_hint is False


def test_a_local_tool_is_read_only_and_not_open_world():
    ann = build_annotations("describe-permission-subjects", "read-only", ())
    assert ann.read_only_hint is True
    assert ann.open_world_hint is False


def test_a_networked_tool_is_open_world():
    ann = build_annotations("list-projects", "read-only", (("GET", "/api/v1/projects"),))
    assert ann.open_world_hint is True


def test_the_title_is_human_readable():
    ann = build_annotations("update-project-member-roles", "admin", ())
    assert ann.title == "Update project member roles"


async def test_every_registered_tool_carries_annotations():
    for name, ann in (await annotations_by_name()).items():
        assert ann is not None, f"{name} has no annotations"
        assert ann.read_only_hint is not None, f"{name} has no readOnlyHint"
        assert ann.destructive_hint is not None, f"{name} has no destructiveHint"


async def test_the_escape_hatch_is_never_advertised_as_read_only():
    """Its min_mode is read-only so GET works everywhere, but at admin it can
    call any endpoint. Deriving from the mode would file a mutating tool under
    read-only, which is exactly the wrong thing to show in a permission UI."""
    ann = (await annotations_by_name())["infisical-api-request"]
    assert ann.read_only_hint is False
    assert ann.destructive_hint is True


async def test_read_and_write_tools_are_actually_distinguishable():
    """The point of the whole exercise: three buckets, not one."""
    ann = await annotations_by_name()
    read_only = {n for n, a in ann.items() if a.read_only_hint}
    destructive = {n for n, a in ann.items() if a.destructive_hint}
    plain_write = set(ann) - read_only - destructive

    assert "list-projects" in read_only
    assert "delete-project" in destructive
    assert "create-secret" in plain_write
    assert read_only and destructive and plain_write


async def test_the_escape_hatch_is_open_world_despite_declaring_no_endpoints():
    """It declares none because it is a catch-all, not because it stays local."""
    ann = (await annotations_by_name())["infisical-api-request"]
    assert ann.open_world_hint is True


def test_acronyms_survive_the_title():
    assert build_annotations("infisical-api-request", "read-only", ()).title == (
        "Infisical API request"
    )
