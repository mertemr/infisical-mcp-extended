"""Every tool's endpoint must exist, and every required field must be sent."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx

from infisical_mcp._generated.permission_catalog import ROTATION_TYPES, SYNC_DESTINATIONS
from infisical_mcp.client import InfisicalClient
from infisical_mcp.config import Config
from infisical_mcp.server import build_registry

HOST = "https://app.infisical.com"
CONTRACT = json.loads(
    (Path(__file__).resolve().parents[1] / "src/infisical_mcp/_generated/api_contract.json").read_text(encoding="utf-8")
)

# Tools whose arguments cannot be synthesised from their schema alone because
# they branch on a value. Each is covered by a dedicated test elsewhere.
BRANCHING_TOOLS = {
    # routes to three endpoint families on `type`; covered in test_tools_members.py
    "list-project-members",
    "add-project-member",
    "update-project-member-roles",
    "remove-project-member",
    # routes on `action`; covered in test_tools_syncs.py
    "trigger-secret-sync",
    # requires emails or usernames, which are optional in the schema;
    # covered in test_tools_members.py
    "invite-members-to-project",
    # path comes from the caller, not from the tool; covered in test_tools_raw.py
    "infisical-api-request",
    # needs a non-empty org roles response to learn the org id; covered by
    # test_org_audit_end_to_end in test_tools_access.py
    "audit-org-access",
}


def full_registry():
    config = Config.from_env(
        {
            "INFISICAL_AUTH_METHOD": "access-token",
            "INFISICAL_TOKEN": "st.abc",
            "INFISICAL_MCP_MODE": "admin",
            "INFISICAL_MCP_TOOLSETS": "core,secrets,syncs,governance,org,kms",
        }
    )
    return build_registry(config, InfisicalClient(config))


def expand(path: str) -> list[str]:
    """Sync and rotation paths are literal per type, so expand the placeholder."""
    if "{destination}" in path:
        return [path.replace("{destination}", d) for d in SYNC_DESTINATIONS]
    if "{rotationType}" in path:
        return [path.replace("{rotationType}", t) for t in ROTATION_TYPES]
    return [path]


def sample(schema: dict[str, Any], name: str) -> Any:
    """A minimal value satisfying one JSON Schema property."""
    if "enum" in schema:
        return schema["enum"][0]
    if "const" in schema:
        return schema["const"]
    for key in ("anyOf", "oneOf", "allOf"):
        if key in schema:
            return sample(schema[key][0], name)
    kind = schema.get("type")
    if kind == "integer" or kind == "number":
        return 1
    if kind == "boolean":
        return False
    if kind == "array":
        # Coupled to the argument name, not the schema: a bare [] satisfies
        # the array type but fails permission validation. Any other
        # required array argument still synthesises as [].
        if name == "permissions":
            return [{"subject": "role", "action": "read"}]
        return []
    if kind == "object":
        return {}
    return f"sample-{name}"


def arguments_for(schema: dict[str, Any]) -> dict[str, Any]:
    properties = schema.get("properties", {})
    return {name: sample(properties[name], name) for name in schema.get("required", [])}


def test_every_declared_endpoint_exists_in_the_spec():
    registry = full_registry()
    missing = []
    for spec in registry.specs:
        for method, path in spec.endpoints:
            for concrete in expand(path):
                entry = CONTRACT.get(concrete)
                if entry is None or method.lower() not in entry:
                    missing.append(f"{spec.name}: {method} {concrete}")
    assert not missing, "Endpoints not present in the OpenAPI contract:\n" + "\n".join(missing)


def test_every_tool_declares_at_least_one_endpoint_or_is_local():
    registry = full_registry()
    local = {"describe-permission-subjects", "describe-org-permission-subjects", "infisical-api-request"}
    undeclared = [spec.name for spec in registry.specs if not spec.endpoints and spec.name not in local]
    assert undeclared == []


def test_the_full_surface_is_registered_in_admin_mode():
    registry = full_registry()
    assert len(registry.registered_names()) == len(registry.specs)
    assert len(set(registry.registered_names())) == len(registry.registered_names())


def registry_for(mode: str, toolsets: str):
    config = Config.from_env(
        {
            "INFISICAL_AUTH_METHOD": "access-token",
            "INFISICAL_TOKEN": "st.abc",
            "INFISICAL_MCP_MODE": mode,
            "INFISICAL_MCP_TOOLSETS": toolsets,
        }
    )
    return build_registry(config, InfisicalClient(config))


def test_readme_tool_counts_are_accurate():
    # README.md states 63 / 82 / 154 tools for these three profiles. This
    # pins those numbers so they can't silently drift out of sync with the
    # code. If this fails, fix the code or the README - never just the
    # expected numbers here without re-checking why the count moved.
    assert len(registry_for("write", "core,secrets").registered_names()) == 63
    assert len(registry_for("admin", "core,secrets").registered_names()) == 82
    assert len(registry_for("admin", "core,secrets,syncs,governance,org,kms").registered_names()) == 154


# Computed once at collection; each test still builds its own registry
# below so respx and client state never leak between tool invocations.
_ALL_TOOL_NAMES = sorted({s.name for s in full_registry().specs})


@pytest.mark.parametrize("tool_name", _ALL_TOOL_NAMES)
async def test_required_fields_are_sent(tool_name):
    if tool_name in BRANCHING_TOOLS:
        pytest.skip("branching tool, covered by its own module test")

    registry = full_registry()
    spec = next(s for s in registry.specs if s.name == tool_name)
    if not spec.endpoints:
        pytest.skip("local tool, makes no request")

    method, path = spec.endpoints[0]
    concrete = expand(path)[0]
    contract = CONTRACT[concrete][method.lower()]

    schema = registry.schema(tool_name)

    with respx.mock(assert_all_called=False) as mock:
        mock.route(host="app.infisical.com").mock(return_value=httpx.Response(200, json={"ok": True}))
        result = await registry.handler(tool_name)(**arguments_for(schema))
        assert "error" not in result, f"{tool_name} failed on synthesised arguments: {result}"
        request = mock.calls[0].request

    body = json.loads(request.content) if request.content else {}
    query = dict(request.url.params)

    for field in contract["body"]:
        assert field in body, f"{tool_name} does not send required body field {field!r}"
    for field in contract["query"]:
        assert field in query, f"{tool_name} does not send required query param {field!r}"
