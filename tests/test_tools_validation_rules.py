import json

import httpx
import respx
from mcp.server.mcpserver import MCPServer

from infisical_mcp.client import InfisicalClient
from infisical_mcp.config import Config
from infisical_mcp.registry import ToolRegistry
from infisical_mcp.tools import validation_rules

HOST = "https://app.infisical.com"
BASE = "/api/v1/secret-validation-rules"


def make_registry(mode="admin"):
    config = Config.from_env(
        {
            "INFISICAL_AUTH_METHOD": "access-token",
            "INFISICAL_TOKEN": "st.abc",
            "INFISICAL_MCP_MODE": mode,
            "INFISICAL_MCP_TOOLSETS": "secrets",
        }
    )
    registry = ToolRegistry(MCPServer("test"), InfisicalClient(config), config)
    validation_rules.register(registry)
    return registry


def tool(registry, name):
    return registry.handler(name)


def test_rule_changes_require_admin_mode():
    assert make_registry(mode="write").registered_names() == ["list-secret-validation-rules"]
    assert len(make_registry().registered_names()) == 4


@respx.mock
async def test_listing_sends_the_project_id():
    route = respx.get(f"{HOST}{BASE}").mock(return_value=httpx.Response(200, json={"secretValidationRules": []}))
    registry = make_registry()
    await tool(registry, "list-secret-validation-rules")(projectId="p1")
    assert route.calls[0].request.url.params["projectId"] == "p1"


@respx.mock
async def test_a_static_rule_sends_key_and_value_constraints_without_nulls():
    route = respx.post(f"{HOST}{BASE}/static-secrets").mock(return_value=httpx.Response(200, json={"rule": {}}))
    registry = make_registry()
    await tool(registry, "create-secret-validation-rule")(
        projectId="p1",
        type="static-secrets",
        name="api-keys",
        secretPath="/apps/**",
        keyConstraints=validation_rules.Constraints(requiredPrefix="APP_"),
        valueConstraints={"minLength": 32, "uniqueAcrossLastVersions": 5},
    )
    assert json.loads(route.calls[0].request.content) == {
        "projectId": "p1",
        "name": "api-keys",
        "secretPath": "/apps/**",
        "keyConstraints": {"requiredPrefix": "APP_"},
        "valueConstraints": {"minLength": 32, "uniqueAcrossLastVersions": 5},
    }


@respx.mock
async def test_a_dynamic_rule_routes_to_its_own_path_with_providers():
    route = respx.post(f"{HOST}{BASE}/dynamic-secrets").mock(return_value=httpx.Response(200, json={"rule": {}}))
    registry = make_registry()
    await tool(registry, "create-secret-validation-rule")(
        projectId="p1",
        type="dynamic-secrets",
        name="db-passwords",
        secretPath="/",
        environment="prod",
        providers=["sql-database"],
        passwordConstraints={"minLength": 24},
    )
    body = json.loads(route.calls[0].request.content)
    assert body["providers"] == ["sql-database"]
    assert body["passwordConstraints"] == {"minLength": 24}
    assert body["environment"] == "prod"


@respx.mock
async def test_a_rotation_rule_without_password_constraints_is_rejected():
    route = respx.post(f"{HOST}{BASE}/secret-rotations").mock(return_value=httpx.Response(200, json={"rule": {}}))
    registry = make_registry()
    result = await tool(registry, "create-secret-validation-rule")(
        projectId="p1", type="secret-rotations", name="r", secretPath="/", providers=["postgres-credentials"]
    )
    assert "passwordConstraints" in result["error"]["message"]
    assert route.call_count == 0


@respx.mock
async def test_a_static_rule_refuses_password_fields():
    route = respx.post(f"{HOST}{BASE}/static-secrets").mock(return_value=httpx.Response(200, json={"rule": {}}))
    registry = make_registry()
    result = await tool(registry, "create-secret-validation-rule")(
        projectId="p1", type="static-secrets", name="r", secretPath="/", passwordConstraints={"minLength": 8}
    )
    assert "dynamic-secrets" in result["error"]["message"]
    assert route.call_count == 0


@respx.mock
async def test_update_refuses_key_constraints_on_a_generated_password_rule():
    route = respx.patch(f"{HOST}{BASE}/dynamic-secrets/r1").mock(return_value=httpx.Response(200, json={"rule": {}}))
    registry = make_registry()
    result = await tool(registry, "update-secret-validation-rule")(
        ruleId="r1", type="dynamic-secrets", keyConstraints={"minLength": 4}
    )
    assert "static-secrets" in result["error"]["message"]
    assert route.call_count == 0


@respx.mock
async def test_update_sends_only_the_supplied_fields_to_the_rule_type_path():
    route = respx.patch(f"{HOST}{BASE}/secret-rotations/r1").mock(return_value=httpx.Response(200, json={"rule": {}}))
    registry = make_registry()
    await tool(registry, "update-secret-validation-rule")(ruleId="r1", type="secret-rotations", isActive=False)
    assert json.loads(route.calls[0].request.content) == {"isActive": False}


@respx.mock
async def test_delete_routes_on_the_rule_type():
    route = respx.delete(f"{HOST}{BASE}/static-secrets/r1").mock(return_value=httpx.Response(200, json={"rule": {}}))
    registry = make_registry()
    await tool(registry, "delete-secret-validation-rule")(ruleId="r1", type="static-secrets")
    assert route.call_count == 1
