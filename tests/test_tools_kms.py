import json

import httpx
import respx
from mcp.server.mcpserver import MCPServer

from infisical_mcp.client import InfisicalClient
from infisical_mcp.config import Config
from infisical_mcp.registry import ToolRegistry
from infisical_mcp.tools import kms

HOST = "https://app.infisical.com"
BASE = "/api/v1/kms/keys"

READ_TOOLS = {
    "list-kms-keys",
    "get-kms-key",
    "get-kms-key-by-name",
    "list-kms-signing-algorithms",
    "get-kms-public-key",
}


def make_registry(mode="admin", **overrides):
    env = {
        "INFISICAL_AUTH_METHOD": "access-token",
        "INFISICAL_TOKEN": "st.abc",
        "INFISICAL_MCP_MODE": mode,
        "INFISICAL_MCP_TOOLSETS": "kms",
    }
    env.update(overrides)
    config = Config.from_env(env)
    registry = ToolRegistry(MCPServer("test"), InfisicalClient(config), config)
    kms.register(registry)
    return registry


def tool(registry, name):
    return registry.handler(name)


def test_read_only_mode_exposes_only_the_gets():
    assert set(make_registry(mode="read-only").registered_names()) == READ_TOOLS


def test_crypto_operations_are_write_and_only_deletion_needs_admin():
    write = set(make_registry(mode="write").registered_names())
    admin = set(make_registry(mode="admin").registered_names())
    assert {"encrypt-with-kms-key", "decrypt-with-kms-key", "sign-with-kms-key", "rotate-kms-key"} <= write
    assert admin - write == {"delete-kms-key"}


@respx.mock
async def test_decrypt_masks_the_plaintext_when_redaction_is_on():
    route = respx.post(f"{HOST}{BASE}/k1/decrypt").mock(
        return_value=httpx.Response(200, json={"plaintext": "aHVudGVyMg=="})
    )
    registry = make_registry(INFISICAL_REDACT_SECRET_VALUES="true")
    result = await tool(registry, "decrypt-with-kms-key")(keyId="k1", ciphertext="Y2lwaGVy")

    assert result["plaintext"] == "[REDACTED]"
    assert json.loads(route.calls[0].request.content) == {"ciphertext": "Y2lwaGVy"}


@respx.mock
async def test_decrypt_returns_the_plaintext_when_redaction_is_off():
    respx.post(f"{HOST}{BASE}/k1/decrypt").mock(return_value=httpx.Response(200, json={"plaintext": "aHVudGVyMg=="}))
    registry = make_registry()
    result = await tool(registry, "decrypt-with-kms-key")(keyId="k1", ciphertext="Y2lwaGVy")
    assert result["plaintext"] == "aHVudGVyMg=="


@respx.mock
async def test_get_by_name_puts_the_name_in_the_path_and_the_project_in_the_query():
    route = respx.get(f"{HOST}{BASE}/key-name/billing-key").mock(return_value=httpx.Response(200, json={"key": {}}))
    registry = make_registry()
    await tool(registry, "get-kms-key-by-name")(projectId="p1", keyName="billing-key")
    assert route.calls[0].request.url.params["projectId"] == "p1"


@respx.mock
async def test_update_sends_only_the_supplied_fields():
    route = respx.patch(f"{HOST}{BASE}/k1").mock(return_value=httpx.Response(200, json={"key": {}}))
    registry = make_registry()
    await tool(registry, "update-kms-key")(keyId="k1", isDisabled=True)
    assert json.loads(route.calls[0].request.content) == {"isDisabled": True}
