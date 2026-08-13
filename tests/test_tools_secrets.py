import json

import httpx
import respx

from infisical_mcp.client import InfisicalClient
from infisical_mcp.config import Config
from infisical_mcp.registry import ToolRegistry
from infisical_mcp.tools import secrets
from mcp.server.mcpserver import MCPServer

HOST = "https://app.infisical.com"


def make_registry(**overrides):
    env = {
        "INFISICAL_AUTH_METHOD": "access-token",
        "INFISICAL_TOKEN": "st.abc",
        "INFISICAL_MCP_TOOLSETS": "secrets",
    }
    env.update(overrides)
    config = Config.from_env(env)
    registry = ToolRegistry(MCPServer("test"), InfisicalClient(config), config)
    secrets.register(registry)
    return registry


def tool(registry, name):
    return registry.handler(name)


def test_writes_are_absent_in_read_only_mode():
    names = make_registry(INFISICAL_MCP_MODE="read-only").registered_names()
    assert set(names) == {"list-secrets", "get-secret"}


@respx.mock
async def test_list_secrets_sends_the_expected_query():
    route = respx.get(f"{HOST}/api/v4/secrets").mock(
        return_value=httpx.Response(200, json={"secrets": []})
    )
    registry = make_registry()
    await tool(registry, "list-secrets")(projectId="p1", environmentSlug="prod")

    query = route.calls[0].request.url.params
    assert query["projectId"] == "p1"
    assert query["environment"] == "prod"
    assert query["secretPath"] == "/"
    assert query["expandSecretReferences"] == "true"
    assert query["includeImports"] == "true"


@respx.mock
async def test_secret_values_are_masked_when_redaction_is_on():
    respx.get(f"{HOST}/api/v4/secrets").mock(
        return_value=httpx.Response(
            200,
            json={"secrets": [{"secretKey": "DB_URL", "secretValue": "postgres://x"}]},
        )
    )
    registry = make_registry(INFISICAL_REDACT_SECRET_VALUES="true")
    result = await tool(registry, "list-secrets")(projectId="p1", environmentSlug="prod")

    assert result["secrets"][0]["secretValue"] == "[REDACTED]"
    assert result["secrets"][0]["secretKey"] == "DB_URL"


@respx.mock
async def test_secret_values_pass_through_when_redaction_is_off():
    respx.get(f"{HOST}/api/v4/secrets").mock(
        return_value=httpx.Response(
            200, json={"secrets": [{"secretKey": "DB_URL", "secretValue": "postgres://x"}]}
        )
    )
    registry = make_registry()
    result = await tool(registry, "list-secrets")(projectId="p1", environmentSlug="prod")
    assert result["secrets"][0]["secretValue"] == "postgres://x"


@respx.mock
async def test_get_secret_masks_the_value_too():
    respx.get(f"{HOST}/api/v4/secrets/DB_URL").mock(
        return_value=httpx.Response(
            200, json={"secret": {"secretKey": "DB_URL", "secretValue": "postgres://x"}}
        )
    )
    registry = make_registry(INFISICAL_REDACT_SECRET_VALUES="true")
    result = await tool(registry, "get-secret")(
        projectId="p1", environmentSlug="prod", secretName="DB_URL"
    )
    assert result["secret"]["secretValue"] == "[REDACTED]"


@respx.mock
async def test_create_secret_defaults_a_missing_value_to_empty_string():
    route = respx.post(f"{HOST}/api/v4/secrets/NEW_KEY").mock(
        return_value=httpx.Response(200, json={"secret": {}})
    )
    registry = make_registry()
    await tool(registry, "create-secret")(
        projectId="p1", environmentSlug="prod", secretName="NEW_KEY"
    )
    body = json.loads(route.calls[0].request.content)
    assert body["secretValue"] == ""
    assert body["environment"] == "prod"


@respx.mock
async def test_update_secret_can_rename_a_secret():
    route = respx.patch(f"{HOST}/api/v4/secrets/OLD").mock(
        return_value=httpx.Response(200, json={"secret": {}})
    )
    registry = make_registry()
    await tool(registry, "update-secret")(
        projectId="p1", environmentSlug="prod", secretName="OLD", newSecretName="NEW"
    )
    body = json.loads(route.calls[0].request.content)
    assert body["newSecretName"] == "NEW"
    assert "secretValue" not in body


@respx.mock
async def test_delete_secret_sends_project_and_environment_in_the_body():
    route = respx.delete(f"{HOST}/api/v4/secrets/GONE").mock(
        return_value=httpx.Response(200, json={"secret": {}})
    )
    registry = make_registry()
    await tool(registry, "delete-secret")(
        projectId="p1", environmentSlug="prod", secretName="GONE"
    )
    body = json.loads(route.calls[0].request.content)
    assert body == {"projectId": "p1", "environment": "prod", "secretPath": "/"}
