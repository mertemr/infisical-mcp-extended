import json

import httpx
import pytest
import respx
from mcp.server.mcpserver import MCPServer

from infisical_mcp.client import InfisicalClient
from infisical_mcp.config import Config
from infisical_mcp.redaction import MASK
from infisical_mcp.registry import ToolRegistry
from infisical_mcp.tools import identities

HOST = "https://app.infisical.com"
UA = "/api/v1/auth/universal-auth/identities"


def make_registry(mode="admin", redact=False):
    config = Config.from_env(
        {
            "INFISICAL_AUTH_METHOD": "access-token",
            "INFISICAL_TOKEN": "st.abc",
            "INFISICAL_MCP_MODE": mode,
            "INFISICAL_MCP_TOOLSETS": "org",
            "INFISICAL_REDACT_SECRET_VALUES": "true" if redact else "",
        }
    )
    registry = ToolRegistry(MCPServer("test"), InfisicalClient(config), config)
    identities.register(registry)
    return registry


def tool(registry, name):
    return registry.handler(name)


def test_every_write_requires_admin_mode():
    reads = {
        "get-identity",
        "get-identity-auth-method",
        "list-identity-client-secrets",
        "get-identity-client-secret",
        "list-identity-tokens",
    }
    assert set(make_registry(mode="write").registered_names()) == reads
    assert set(make_registry(mode="read-only").registered_names()) == reads
    admin = set(make_registry().registered_names())
    assert reads < admin
    assert len(admin) == 16


@respx.mock
async def test_create_sends_the_org_role_and_drops_unset_fields():
    route = respx.post(f"{HOST}/api/v1/identities").mock(return_value=httpx.Response(200, json={"identity": {}}))
    await tool(make_registry(), "create-identity")(name="ci", organizationId="o1", role="member")

    body = json.loads(route.calls[0].request.content)
    assert body == {"name": "ci", "organizationId": "o1", "role": "member"}


@pytest.mark.parametrize("method", identities.AUTH_METHODS)
@respx.mock
async def test_auth_method_lookup_routes_to_the_method_family(method):
    route = respx.get(f"{HOST}/api/v1/auth/{method}/identities/i1").mock(return_value=httpx.Response(200, json={}))
    await tool(make_registry(), "get-identity-auth-method")(identityId="i1", method=method)
    assert route.call_count == 1


@respx.mock
async def test_kubernetes_token_reviewer_jwt_is_masked_when_redaction_is_on():
    payload = {"identityKubernetesAuth": {"tokenReviewerJwt": "eyJ.jwt", "kubernetesHost": "https://k8s"}}
    respx.get(f"{HOST}/api/v1/auth/kubernetes-auth/identities/i1").mock(return_value=httpx.Response(200, json=payload))

    redacted = await tool(make_registry(redact=True), "get-identity-auth-method")(
        identityId="i1", method="kubernetes-auth"
    )
    assert redacted["identityKubernetesAuth"] == {"tokenReviewerJwt": MASK, "kubernetesHost": "https://k8s"}

    plain = await tool(make_registry(), "get-identity-auth-method")(identityId="i1", method="kubernetes-auth")
    assert plain["identityKubernetesAuth"]["tokenReviewerJwt"] == "eyJ.jwt"


@respx.mock
async def test_attach_wraps_trusted_ips_and_omits_unset_settings():
    route = respx.post(f"{HOST}{UA}/i1").mock(return_value=httpx.Response(200, json={"identityUniversalAuth": {}}))
    await tool(make_registry(), "attach-identity-universal-auth")(
        identityId="i1",
        accessTokenTrustedIps=["10.0.0.0/8", "203.0.113.4"],
        accessTokenTTL=3600,
    )

    body = json.loads(route.calls[0].request.content)
    assert body == {
        "accessTokenTrustedIps": [{"ipAddress": "10.0.0.0/8"}, {"ipAddress": "203.0.113.4"}],
        "accessTokenTTL": 3600,
    }


@respx.mock
async def test_update_sends_only_the_supplied_fields():
    route = respx.patch(f"{HOST}{UA}/i1").mock(return_value=httpx.Response(200, json={"identityUniversalAuth": {}}))
    await tool(make_registry(), "update-identity-universal-auth")(
        identityId="i1", clientSecretTrustedIps=["0.0.0.0/0"], lockoutEnabled=False
    )

    body = json.loads(route.calls[0].request.content)
    assert body == {"clientSecretTrustedIps": [{"ipAddress": "0.0.0.0/0"}], "lockoutEnabled": False}


@respx.mock
async def test_a_new_client_secret_is_masked_only_when_redaction_is_on():
    payload = {"clientSecret": "cs.live", "clientSecretData": {"id": "c1", "clientSecretPrefix": "cs.l"}}
    route = respx.post(f"{HOST}{UA}/i1/client-secrets").mock(return_value=httpx.Response(200, json=payload))

    redacted = await tool(make_registry(redact=True), "create-identity-client-secret")(identityId="i1", ttl=600)
    assert redacted["clientSecret"] == MASK
    assert redacted["clientSecretData"]["clientSecretPrefix"] == "cs.l"
    assert json.loads(route.calls[0].request.content) == {"ttl": 600}

    plain = await tool(make_registry(), "create-identity-client-secret")(identityId="i1")
    assert plain["clientSecret"] == "cs.live"


@respx.mock
async def test_a_new_token_auth_token_is_masked_when_redaction_is_on():
    payload = {"accessToken": "tok.live", "expiresIn": 60, "tokenData": {"id": "t1", "accessTokenTTL": 60}}
    respx.post(f"{HOST}/api/v1/auth/token-auth/identities/i1/tokens").mock(
        return_value=httpx.Response(200, json=payload)
    )

    result = await tool(make_registry(redact=True), "create-identity-token")(identityId="i1", name="ci")
    assert result["accessToken"] == MASK
    assert result["tokenData"] == {"id": "t1", "accessTokenTTL": 60}


@respx.mock
async def test_client_secret_revoke_posts_to_the_revoke_path():
    route = respx.post(f"{HOST}{UA}/i1/client-secrets/c1/revoke").mock(
        return_value=httpx.Response(200, json={"clientSecretData": {"id": "c1"}})
    )
    await tool(make_registry(), "revoke-identity-client-secret")(identityId="i1", clientSecretId="c1")
    assert route.call_count == 1


@pytest.mark.parametrize("method", ["universal-auth", "ldap-auth"])
@respx.mock
async def test_clear_lockouts_routes_to_the_method_family(method):
    route = respx.post(f"{HOST}/api/v1/auth/{method}/identities/i1/clear-lockouts").mock(
        return_value=httpx.Response(200, json={"deleted": 1})
    )
    await tool(make_registry(), "clear-identity-auth-lockouts")(identityId="i1", method=method)
    assert route.call_count == 1
