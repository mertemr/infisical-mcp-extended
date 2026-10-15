import json

import httpx
import pytest
import respx
from mcp.server.mcpserver import MCPServer

from infisical_mcp.client import InfisicalClient
from infisical_mcp.config import Config
from infisical_mcp.registry import ToolRegistry
from infisical_mcp.tools import secrets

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
    assert set(names) == {
        "list-secrets",
        "get-secret",
        "get-secret-by-id",
        "get-secret-reference-tree",
        "get-secret-reference-dependency-tree",
    }


def test_every_secret_tool_registers_at_write_and_none_needs_admin():
    registry = make_registry(INFISICAL_MCP_MODE="write")
    assert len(registry.registered_names()) == len(registry.specs)
    assert {spec.min_mode for spec in registry.specs} == {"read-only", "write"}


@respx.mock
async def test_list_secrets_sends_the_expected_query():
    route = respx.get(f"{HOST}/api/v4/secrets").mock(return_value=httpx.Response(200, json={"secrets": []}))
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
        return_value=httpx.Response(200, json={"secrets": [{"secretKey": "DB_URL", "secretValue": "postgres://x"}]})
    )
    registry = make_registry()
    result = await tool(registry, "list-secrets")(projectId="p1", environmentSlug="prod")
    assert result["secrets"][0]["secretValue"] == "postgres://x"


@respx.mock
async def test_get_secret_masks_the_value_too():
    respx.get(f"{HOST}/api/v4/secrets/DB_URL").mock(
        return_value=httpx.Response(200, json={"secret": {"secretKey": "DB_URL", "secretValue": "postgres://x"}})
    )
    registry = make_registry(INFISICAL_REDACT_SECRET_VALUES="true")
    result = await tool(registry, "get-secret")(projectId="p1", environmentSlug="prod", secretName="DB_URL")
    assert result["secret"]["secretValue"] == "[REDACTED]"


@respx.mock
async def test_create_secret_defaults_a_missing_value_to_empty_string():
    route = respx.post(f"{HOST}/api/v4/secrets/NEW_KEY").mock(return_value=httpx.Response(200, json={"secret": {}}))
    registry = make_registry()
    await tool(registry, "create-secret")(projectId="p1", environmentSlug="prod", secretName="NEW_KEY")
    body = json.loads(route.calls[0].request.content)
    assert body["secretValue"] == ""
    assert body["environment"] == "prod"


@respx.mock
async def test_update_secret_can_rename_a_secret():
    route = respx.patch(f"{HOST}/api/v4/secrets/OLD").mock(return_value=httpx.Response(200, json={"secret": {}}))
    registry = make_registry()
    await tool(registry, "update-secret")(projectId="p1", environmentSlug="prod", secretName="OLD", newSecretName="NEW")
    body = json.loads(route.calls[0].request.content)
    assert body["newSecretName"] == "NEW"
    assert "secretValue" not in body


@respx.mock
async def test_delete_secret_sends_project_and_environment_in_the_body():
    route = respx.delete(f"{HOST}/api/v4/secrets/GONE").mock(return_value=httpx.Response(200, json={"secret": {}}))
    registry = make_registry()
    await tool(registry, "delete-secret")(projectId="p1", environmentSlug="prod", secretName="GONE")
    body = json.loads(route.calls[0].request.content)
    assert body == {"projectId": "p1", "environment": "prod", "secretPath": "/"}


@respx.mock
async def test_create_secret_sends_metadata_reminder_and_type():
    route = respx.post(f"{HOST}/api/v4/secrets/K").mock(return_value=httpx.Response(200, json={"secret": {}}))
    registry = make_registry()
    await tool(registry, "create-secret")(
        projectId="p1",
        environmentSlug="prod",
        secretName="K",
        secretValue="v",
        type="personal",
        secretMetadata=[{"key": "owner", "value": "team-a"}],
        skipMultilineEncoding=True,
        secretReminderNote="rotate",
        secretReminderRepeatDays=30,
    )
    body = json.loads(route.calls[0].request.content)
    assert body["type"] == "personal"
    assert body["secretMetadata"] == [{"key": "owner", "value": "team-a"}]
    assert body["skipMultilineEncoding"] is True
    assert body["secretReminderNote"] == "rotate"
    assert body["secretReminderRepeatDays"] == 30


@respx.mock
async def test_update_secret_sends_reminder_recipients_and_drops_unset_fields():
    route = respx.patch(f"{HOST}/api/v4/secrets/K").mock(return_value=httpx.Response(200, json={"secret": {}}))
    registry = make_registry()
    await tool(registry, "update-secret")(
        projectId="p1", environmentSlug="prod", secretName="K", secretReminderRecipients=["u1"]
    )
    body = json.loads(route.calls[0].request.content)
    assert body["secretReminderRecipients"] == ["u1"]
    assert "secretMetadata" not in body
    assert "type" not in body


@respx.mock
async def test_a_rename_does_not_leak_the_value_when_redaction_is_on():
    respx.patch(f"{HOST}/api/v4/secrets/OLD").mock(
        return_value=httpx.Response(200, json={"secret": {"secretKey": "NEW", "secretValue": "hunter2"}})
    )
    registry = make_registry(INFISICAL_REDACT_SECRET_VALUES="true")
    result = await tool(registry, "update-secret")(
        projectId="p1", environmentSlug="prod", secretName="OLD", newSecretName="NEW"
    )
    assert result["secret"]["secretValue"] == "[REDACTED]"


@respx.mock
async def test_get_secret_by_id_masks_the_value_and_encrypted_metadata_only():
    metadata = [
        {"key": "owner", "value": "team-a", "isEncrypted": False},
        {"key": "pin", "value": "1234", "isEncrypted": True},
    ]
    respx.get(f"{HOST}/api/v4/secrets/id/s1").mock(
        return_value=httpx.Response(200, json={"secret": {"id": "s1", "secretValue": "x", "secretMetadata": metadata}})
    )
    registry = make_registry(INFISICAL_REDACT_SECRET_VALUES="true")
    result = await tool(registry, "get-secret-by-id")(secretId="s1")
    assert result["secret"]["secretValue"] == "[REDACTED]"
    assert result["secret"]["secretMetadata"] == [
        {"key": "owner", "value": "team-a", "isEncrypted": False},
        {"key": "pin", "value": "[REDACTED]", "isEncrypted": True},
    ]


SECRET = {"secretKey": "K", "secretValue": "hunter2"}


@pytest.mark.parametrize(
    ("method", "path", "name", "kwargs", "response"),
    [
        ("POST", "K", "create-secret", {"environmentSlug": "prod", "secretName": "K"}, {"secret": SECRET}),
        ("DELETE", "K", "delete-secret", {"environmentSlug": "prod", "secretName": "K"}, {"secret": SECRET}),
        (
            "PATCH",
            "batch",
            "update-secrets-batch",
            {"environmentSlug": "prod", "secrets": [{"secretKey": "K"}]},
            {"secrets": [SECRET]},
        ),
        (
            "DELETE",
            "batch",
            "delete-secrets-batch",
            {"environmentSlug": "prod", "secrets": [{"secretKey": "K"}]},
            {"secrets": [SECRET]},
        ),
    ],
)
@respx.mock
async def test_mutation_responses_mask_the_value(method, path, name, kwargs, response):
    respx.route(method=method, url=f"{HOST}/api/v4/secrets/{path}").mock(
        return_value=httpx.Response(200, json=response)
    )
    registry = make_registry(INFISICAL_REDACT_SECRET_VALUES="true")
    result = json.dumps(await tool(registry, name)(projectId="p1", **kwargs))
    assert "hunter2" not in result
    assert "[REDACTED]" in result


@respx.mock
async def test_move_sends_default_paths_and_drops_unset_overwrite():
    route = respx.post(f"{HOST}/api/v4/secrets/move").mock(return_value=httpx.Response(200, json={}))
    registry = make_registry()
    await tool(registry, "move-secrets")(
        projectId="p1", sourceEnvironment="dev", destinationEnvironment="prod", secretIds=["s1"]
    )
    body = json.loads(route.calls[0].request.content)
    assert body == {
        "projectId": "p1",
        "sourceEnvironment": "dev",
        "sourceSecretPath": "/",
        "destinationEnvironment": "prod",
        "destinationSecretPath": "/",
        "secretIds": ["s1"],
    }


@respx.mock
async def test_reference_tree_masks_every_node_value_and_the_expanded_value():
    route = respx.get(f"{HOST}/api/v4/secrets/DB_URL/secret-reference-tree").mock(
        return_value=httpx.Response(
            200,
            json={
                "tree": {
                    "key": "DB_URL",
                    "value": "postgres://${DB_PASS}",
                    "children": [{"key": "DB_PASS", "value": "hunter2", "children": []}],
                },
                "value": "postgres://hunter2",
            },
        )
    )
    registry = make_registry(INFISICAL_REDACT_SECRET_VALUES="true")
    result = await tool(registry, "get-secret-reference-tree")(
        projectId="p1", environmentSlug="prod", secretName="DB_URL"
    )

    assert route.calls[0].request.url.params["environment"] == "prod"
    assert result["value"] == "[REDACTED]"
    assert result["tree"]["value"] == "[REDACTED]"
    assert result["tree"]["children"][0] == {"key": "DB_PASS", "value": "[REDACTED]", "children": []}


@respx.mock
async def test_dependency_tree_masks_node_values():
    respx.get(f"{HOST}/api/v4/secrets/DB_PASS/reference-dependency-tree").mock(
        return_value=httpx.Response(200, json={"tree": {"key": "DB_PASS", "value": "hunter2", "children": []}})
    )
    registry = make_registry(INFISICAL_REDACT_SECRET_VALUES="true")
    result = await tool(registry, "get-secret-reference-dependency-tree")(
        projectId="p1", environmentSlug="prod", secretName="DB_PASS"
    )
    assert result["tree"]["value"] == "[REDACTED]"
    assert result["tree"]["key"] == "DB_PASS"


@respx.mock
async def test_batch_create_drops_unset_entry_fields_and_masks_the_response():
    route = respx.post(f"{HOST}/api/v4/secrets/batch").mock(
        return_value=httpx.Response(200, json={"secrets": [{"secretKey": "A", "secretValue": "1"}]})
    )
    registry = make_registry(INFISICAL_REDACT_SECRET_VALUES="true")
    result = await tool(registry, "create-secrets-batch")(
        projectId="p1",
        environmentSlug="prod",
        secrets=[
            {"secretKey": "A", "secretValue": "1", "secretMetadata": [{"key": "k", "isEncrypted": True}]},
            {"secretKey": "B", "secretValue": ""},
        ],
    )

    body = json.loads(route.calls[0].request.content)
    assert body["secrets"] == [
        {"secretKey": "A", "secretValue": "1", "secretMetadata": [{"key": "k", "isEncrypted": True}]},
        {"secretKey": "B", "secretValue": ""},
    ]
    assert body["secretPath"] == "/"
    assert result["secrets"][0]["secretValue"] == "[REDACTED]"


@respx.mock
async def test_batch_entry_with_an_unknown_field_is_rejected_before_the_request():
    route = respx.post(f"{HOST}/api/v4/secrets/batch").mock(return_value=httpx.Response(200, json={"secrets": []}))
    registry = make_registry()
    result = await tool(registry, "create-secrets-batch")(
        projectId="p1", environmentSlug="prod", secrets=[{"secretKey": "A", "secretValue": "1", "value": "typo"}]
    )
    assert "error" in result
    assert route.call_count == 0


@respx.mock
async def test_batch_update_sends_mode_and_per_entry_path():
    route = respx.patch(f"{HOST}/api/v4/secrets/batch").mock(return_value=httpx.Response(200, json={"secrets": []}))
    registry = make_registry()
    await tool(registry, "update-secrets-batch")(
        projectId="p1",
        environmentSlug="prod",
        mode="upsert",
        secrets=[{"secretKey": "A", "secretValue": "2", "secretPath": "/app"}],
    )
    body = json.loads(route.calls[0].request.content)
    assert body["mode"] == "upsert"
    assert body["secrets"] == [{"secretKey": "A", "secretValue": "2", "secretPath": "/app"}]


@respx.mock
async def test_batch_delete_sends_keys_with_optional_type():
    route = respx.delete(f"{HOST}/api/v4/secrets/batch").mock(return_value=httpx.Response(200, json={"secrets": []}))
    registry = make_registry()
    await tool(registry, "delete-secrets-batch")(
        projectId="p1", environmentSlug="prod", secrets=[{"secretKey": "A"}, {"secretKey": "B", "type": "personal"}]
    )
    body = json.loads(route.calls[0].request.content)
    assert body["secrets"] == [{"secretKey": "A"}, {"secretKey": "B", "type": "personal"}]


@respx.mock
async def test_duplicate_passes_attributes_to_copy_through():
    route = respx.post(f"{HOST}/api/v4/secrets/duplicate").mock(return_value=httpx.Response(200, json={"results": []}))
    registry = make_registry()
    await tool(registry, "duplicate-secret")(
        projectId="p1",
        sourceEnvironment="dev",
        destinationEnvironment="prod",
        secretIds=["s1"],
        attributesToCopy={"value": True, "tags": True},
    )
    body = json.loads(route.calls[0].request.content)
    assert body["attributesToCopy"] == {"value": True, "tags": True}
    assert body["sourceSecretPath"] == "/"
    assert "shouldOverwrite" not in body
