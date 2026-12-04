import json

import httpx
import respx
from mcp.server.mcpserver import MCPServer

from infisical_mcp.client import InfisicalClient
from infisical_mcp.config import Config
from infisical_mcp.registry import ToolRegistry
from infisical_mcp.tools import rotations

HOST = "https://app.infisical.com"
BASE = f"{HOST}/api/v2/secret-rotations"

READS = {
    "list-secret-rotation-options",
    "list-secret-rotations",
    "list-secret-rotations-by-type",
    "get-secret-rotation",
    "get-secret-rotation-by-name",
    "get-rotation-generated-credentials",
}


def make_registry(mode="admin", redact="false"):
    config = Config.from_env(
        {
            "INFISICAL_AUTH_METHOD": "access-token",
            "INFISICAL_TOKEN": "st.abc",
            "INFISICAL_MCP_MODE": mode,
            "INFISICAL_MCP_TOOLSETS": "secrets",
            "INFISICAL_REDACT_SECRET_VALUES": redact,
        }
    )
    registry = ToolRegistry(MCPServer("test"), InfisicalClient(config), config)
    rotations.register(registry)
    return registry


def tool(registry, name):
    return registry.handler(name)


def test_deleting_a_rotation_requires_admin_mode():
    assert set(make_registry(mode="read-only").registered_names()) == READS
    assert set(make_registry(mode="write").registered_names()) == READS | {
        "create-secret-rotation",
        "update-secret-rotation",
        "rotate-secrets-now",
    }
    assert "delete-secret-rotation" in make_registry(mode="admin").registered_names()


@respx.mock
async def test_listing_rotations_uses_project_id():
    route = respx.get(BASE).mock(return_value=httpx.Response(200, json={"secretRotations": []}))
    await tool(make_registry(), "list-secret-rotations")(projectId="p1")
    assert route.calls[0].request.url.params["projectId"] == "p1"


@respx.mock
async def test_listing_by_type_interpolates_the_rotation_type():
    route = respx.get(f"{BASE}/postgres-credentials").mock(
        return_value=httpx.Response(200, json={"secretRotations": []})
    )
    registry = make_registry()
    await tool(registry, "list-secret-rotations-by-type")(rotationType="postgres-credentials", projectId="p1")
    assert route.calls[0].request.url.params["projectId"] == "p1"


@respx.mock
async def test_get_by_name_sends_the_location_as_query_parameters():
    route = respx.get(f"{BASE}/postgres-credentials/rotation-name/pg-main").mock(
        return_value=httpx.Response(200, json={"secretRotation": {"id": "r1"}})
    )
    registry = make_registry()
    await tool(registry, "get-secret-rotation-by-name")(
        rotationType="postgres-credentials", rotationName="pg-main", projectId="p1", environment="prod"
    )

    query = route.calls[0].request.url.params
    assert (query["projectId"], query["environment"], query["secretPath"]) == ("p1", "prod", "/")


@respx.mock
async def test_create_passes_the_provider_objects_through():
    route = respx.post(f"{BASE}/postgres-credentials").mock(
        return_value=httpx.Response(200, json={"secretRotation": {"id": "r1"}})
    )
    registry = make_registry()
    await tool(registry, "create-secret-rotation")(
        rotationType="postgres-credentials",
        name="pg-main",
        projectId="p1",
        connectionId="c1",
        environment="prod",
        secretPath="/db",
        rotationInterval=30,
        parameters={"username1": "app_a", "username2": "app_b"},
        secretsMapping={"username": "DB_USER", "password": "DB_PASSWORD"},
        rotateAtUtc={"hours": 3, "minutes": 0},
    )

    body = json.loads(route.calls[0].request.content)
    assert body["parameters"]["username2"] == "app_b"
    assert body["secretsMapping"]["password"] == "DB_PASSWORD"
    assert body["rotateAtUtc"] == {"hours": 3, "minutes": 0}
    assert "temporaryParameters" not in body, "only four types accept it, so it must be omitted when unset"


@respx.mock
async def test_update_sends_only_the_supplied_fields():
    route = respx.patch(f"{BASE}/postgres-credentials/r1").mock(
        return_value=httpx.Response(200, json={"secretRotation": {"id": "r1"}})
    )
    registry = make_registry()
    await tool(registry, "update-secret-rotation")(
        rotationType="postgres-credentials", rotationId="r1", isAutoRotationEnabled=False
    )
    assert json.loads(route.calls[0].request.content) == {"isAutoRotationEnabled": False}


@respx.mock
async def test_delete_keeps_secrets_and_credentials_unless_asked():
    route = respx.delete(f"{BASE}/postgres-credentials/r1").mock(
        return_value=httpx.Response(200, json={"secretRotation": {"id": "r1"}})
    )
    registry = make_registry()
    await tool(registry, "delete-secret-rotation")(rotationType="postgres-credentials", rotationId="r1")
    await tool(registry, "delete-secret-rotation")(
        rotationType="postgres-credentials", rotationId="r1", deleteSecrets=True, revokeGeneratedCredentials=True
    )

    default, explicit = (call.request.url.params for call in route.calls)
    assert (default["deleteSecrets"], default["revokeGeneratedCredentials"]) == ("false", "false")
    assert (explicit["deleteSecrets"], explicit["revokeGeneratedCredentials"]) == ("true", "true")


@respx.mock
async def test_rotate_now_hits_the_rotate_secrets_endpoint():
    route = respx.post(f"{BASE}/aws-iam-user-secret/r1/rotate-secrets").mock(
        return_value=httpx.Response(200, json={"secretRotation": {"id": "r1"}})
    )
    registry = make_registry()
    await tool(registry, "rotate-secrets-now")(rotationType="aws-iam-user-secret", rotationId="r1")
    assert route.call_count == 1


@respx.mock
async def test_generated_credentials_are_masked_when_redaction_is_on():
    respx.get(f"{BASE}/aws-iam-user-secret/r1/generated-credentials").mock(
        return_value=httpx.Response(
            200,
            json={
                "generatedCredentials": [{"accessKeyId": "AKIA1", "secretAccessKey": "s3cr3t"}],
                "activeIndex": 0,
                "rotationId": "r1",
                "type": "aws-iam-user-secret",
            },
        )
    )
    registry = make_registry(redact="true")
    result = await tool(registry, "get-rotation-generated-credentials")(
        rotationType="aws-iam-user-secret", rotationId="r1"
    )

    # Credential keys differ per type, so the whole container is masked.
    assert result["generatedCredentials"] == "[REDACTED]"
    assert result["activeIndex"] == 0, "which credential is active must survive redaction"
