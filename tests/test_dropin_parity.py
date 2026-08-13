"""Pins the drop-in-replacement promise: the original 10 tools, unchanged,
plus the one documented exception (invite-members-to-project needs admin)."""

from __future__ import annotations

from infisical_mcp.client import InfisicalClient
from infisical_mcp.config import Config
from infisical_mcp.server import build_registry

ORIGINAL_TOOL_NAMES = (
    "create-secret",
    "delete-secret",
    "update-secret",
    "list-secrets",
    "get-secret",
    "create-project",
    "create-environment",
    "create-folder",
    "invite-members-to-project",
    "list-projects",
)

SECRET_TOOLS_WITH_SECRET_NAME = ("get-secret", "create-secret", "update-secret", "delete-secret")


def registry_for(mode: str, toolsets: str = "core,secrets"):
    config = Config.from_env(
        {
            "INFISICAL_AUTH_METHOD": "access-token",
            "INFISICAL_TOKEN": "st.abc",
            "INFISICAL_MCP_MODE": mode,
            "INFISICAL_MCP_TOOLSETS": toolsets,
        }
    )
    return build_registry(config, InfisicalClient(config))


def test_all_ten_original_tools_are_registered_at_admin():
    names = registry_for("admin").registered_names()
    for name in ORIGINAL_TOOL_NAMES:
        assert name in names, f"{name} missing at mode=admin"


def test_inherited_argument_names_survive():
    registry = registry_for("admin")
    for name in ("list-secrets", "get-secret", "create-secret", "update-secret", "delete-secret"):
        properties = registry.schema(name)["properties"]
        for expected in ("projectId", "environmentSlug", "secretPath"):
            assert expected in properties, f"{name} lost argument {expected!r}"

    for name in SECRET_TOOLS_WITH_SECRET_NAME:
        properties = registry.schema(name)["properties"]
        assert "secretName" in properties, f"{name} lost argument 'secretName'"


def test_invite_members_is_admin_gated_not_registered_at_write():
    names = registry_for("write").registered_names()
    assert "invite-members-to-project" not in names
