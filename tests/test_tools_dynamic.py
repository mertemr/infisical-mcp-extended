import json

import httpx
import respx

from infisical_mcp.client import InfisicalClient
from infisical_mcp.config import Config
from infisical_mcp.registry import ToolRegistry
from infisical_mcp.tools import dynamic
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
    dynamic.register(registry)
    return registry


def tool(registry, name):
    return registry.handler(name)


@respx.mock
async def test_listing_uses_project_slug_not_project_id():
    route = respx.get(f"{HOST}/api/v1/dynamic-secrets").mock(
        return_value=httpx.Response(200, json={"dynamicSecrets": []})
    )
    registry = make_registry()
    await tool(registry, "list-dynamic-secrets")(projectSlug="billing", environmentSlug="prod")

    query = route.calls[0].request.url.params
    assert query["projectSlug"] == "billing"
    assert query["environmentSlug"] == "prod"
    assert "projectId" not in query


@respx.mock
async def test_create_passes_the_provider_object_through():
    route = respx.post(f"{HOST}/api/v1/dynamic-secrets").mock(
        return_value=httpx.Response(200, json={"dynamicSecret": {}})
    )
    registry = make_registry()
    await tool(registry, "create-dynamic-secret")(
        projectSlug="billing",
        environmentSlug="prod",
        name="pg-readonly",
        defaultTTL="1h",
        provider={"type": "postgres", "inputs": {"host": "db"}},
    )
    body = json.loads(route.calls[0].request.content)
    assert body["provider"]["type"] == "postgres"
    assert body["defaultTTL"] == "1h"
    assert body["projectSlug"] == "billing"
    assert "projectId" not in body


@respx.mock
async def test_a_lease_response_is_redacted_when_redaction_is_on():
    route = respx.post(f"{HOST}/api/v1/dynamic-secrets/leases").mock(
        return_value=httpx.Response(
            200,
            json={
                "lease": {"id": "l1", "expireAt": "2026-01-01"},
                "data": {"DB_USERNAME": "svc", "DB_PASSWORD": "hunter2"},
            },
        )
    )
    registry = make_registry(INFISICAL_REDACT_SECRET_VALUES="true")
    result = await tool(registry, "create-dynamic-secret-lease")(
        projectSlug="billing", environmentSlug="prod", dynamicSecretName="pg-readonly"
    )
    # The whole container is masked: a lease's keys are provider-specific, so there
    # is no scalar `secretValue` to match on and a per-key mask would miss them.
    assert result["data"] == "[REDACTED]"
    assert result["lease"]["id"] == "l1", "lease metadata must survive redaction"
    assert result["lease"]["expireAt"] == "2026-01-01"
    body = json.loads(route.calls[0].request.content)
    assert body["projectSlug"] == "billing"
    assert "projectId" not in body


@respx.mock
async def test_revoking_a_lease_uses_the_lease_id_path():
    route = respx.delete(f"{HOST}/api/v1/dynamic-secrets/leases/l1").mock(
        return_value=httpx.Response(200, json={"lease": {}})
    )
    registry = make_registry()
    await tool(registry, "revoke-dynamic-secret-lease")(
        projectSlug="billing", environmentSlug="prod", leaseId="l1"
    )
    assert route.call_count == 1
    body = json.loads(route.calls[0].request.content)
    assert body["projectSlug"] == "billing"
    assert "projectId" not in body


@respx.mock
async def test_listing_rotations_uses_project_id():
    route = respx.get(f"{HOST}/api/v2/secret-rotations").mock(
        return_value=httpx.Response(200, json={"secretRotations": []})
    )
    registry = make_registry()
    await tool(registry, "list-secret-rotations")(projectId="p1")
    assert route.calls[0].request.url.params["projectId"] == "p1"


@respx.mock
async def test_deleting_uses_project_slug_and_name_in_path():
    route = respx.delete(f"{HOST}/api/v1/dynamic-secrets/pg-main").mock(
        return_value=httpx.Response(200, json={"dynamicSecret": {}})
    )
    registry = make_registry()
    await tool(registry, "delete-dynamic-secret")(
        projectSlug="billing", environmentSlug="prod", name="pg-main"
    )
    body = json.loads(route.calls[0].request.content)
    assert body["projectSlug"] == "billing"
    assert body["environmentSlug"] == "prod"
    assert "projectId" not in body
