"""Machine identities, how they authenticate, and the credentials they log in with."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import Field

from ..redaction import redact
from ..registry import ToolRegistry

IDENTITIES = "/api/v1/identities"
AUTH = "/api/v1/auth"
UNIVERSAL_AUTH = f"{AUTH}/universal-auth/identities"

# Every auth method family with a GET /api/v1/auth/{method}/identities/{identityId}
# in the contract. universal-auth comes first so it is the routing default.
AUTH_METHODS = (
    "universal-auth",
    "alicloud-auth",
    "aws-auth",
    "azure-auth",
    "gcp-auth",
    "jwt-auth",
    "kubernetes-auth",
    "ldap-auth",
    "oci-auth",
    "oidc-auth",
    "spiffe-auth",
    "tls-cert-auth",
    "token-auth",
)
AuthMethod = Literal[AUTH_METHODS]  # type: ignore[valid-type]
LOCKOUT_METHODS = ("universal-auth", "ldap-auth")
LockoutMethod = Literal[LOCKOUT_METHODS]  # type: ignore[valid-type]

# A new client secret, a new token-auth access token, and the Kubernetes
# token-reviewer JWT stored on a kubernetes-auth config.
CREDENTIAL_KEYS = frozenset({"clientSecret", "accessToken", "tokenReviewerJwt"})

ORG_ROLE = Field(description="Org role slug: 'no-access', 'member', 'admin' or a custom org role slug.")
METADATA = Field(description="List of {'key': ..., 'value': ...}. Replaces the identity's whole metadata list.")
TRUSTED_IPS = Field(description="IPs or CIDR ranges, e.g. ['203.0.113.4', '10.0.0.0/8']. ['0.0.0.0/0', '::/0'] = any.")
SECONDS = Field(description="Seconds.")
LOCKOUT_THRESHOLD = Field(description="Failed logins (1-30) before the method locks.")


def _trusted_ips(ips: list[str] | None) -> list[dict[str, str]] | None:
    return None if ips is None else [{"ipAddress": ip} for ip in ips]


def register(registry: ToolRegistry) -> None:
    client = registry.client
    should_redact = registry.config.redact_secret_values

    @registry.tool(
        name="get-identity",
        toolset="org",
        min_mode="read-only",
        endpoints=(("GET", f"{IDENTITIES}/{{identityId}}"),),
    )
    async def get_identity(identityId: str) -> dict[str, Any]:
        """Get a machine identity: org role, auth methods, metadata, last login, and
        which auth methods are currently locked out (activeLockoutAuthMethods)."""
        return await client.request("GET", f"{IDENTITIES}/{identityId}")

    @registry.tool(
        name="create-identity",
        toolset="org",
        min_mode="admin",
        endpoints=(("POST", IDENTITIES),),
    )
    async def create_identity(
        name: str,
        organizationId: str,
        role: Annotated[str | None, ORG_ROLE] = None,
        hasDeleteProtection: bool | None = None,
        metadata: Annotated[list[dict[str, str]] | None, METADATA] = None,
    ) -> dict[str, Any]:
        """Create a machine identity in an organization.

        It gets the org role given (Infisical defaults to 'no-access') and no way
        to log in until an auth method such as universal auth is attached.
        """
        return await client.request(
            "POST",
            IDENTITIES,
            json={
                "name": name,
                "organizationId": organizationId,
                "role": role,
                "hasDeleteProtection": hasDeleteProtection,
                "metadata": metadata,
            },
        )

    @registry.tool(
        name="update-identity",
        toolset="org",
        min_mode="admin",
        endpoints=(("PATCH", f"{IDENTITIES}/{{identityId}}"),),
    )
    async def update_identity(
        identityId: str,
        name: str | None = None,
        role: Annotated[str | None, ORG_ROLE] = None,
        hasDeleteProtection: bool | None = None,
        metadata: Annotated[list[dict[str, str]] | None, METADATA] = None,
    ) -> dict[str, Any]:
        """Update a machine identity's name, org role, delete protection or metadata.
        Only supplied fields change; metadata, when sent, replaces the whole list."""
        return await client.request(
            "PATCH",
            f"{IDENTITIES}/{identityId}",
            json={
                "name": name,
                "role": role,
                "hasDeleteProtection": hasDeleteProtection,
                "metadata": metadata,
            },
        )

    @registry.tool(
        name="delete-identity",
        toolset="org",
        min_mode="admin",
        endpoints=(("DELETE", f"{IDENTITIES}/{{identityId}}"),),
    )
    async def delete_identity(identityId: str) -> dict[str, Any]:
        """Delete a machine identity. Irreversible.

        Everything authenticating as it loses access at once. Fails while
        hasDeleteProtection is on.
        """
        return await client.request("DELETE", f"{IDENTITIES}/{identityId}")

    @registry.tool(
        name="get-identity-auth-method",
        toolset="org",
        min_mode="read-only",
        endpoints=tuple(("GET", f"{AUTH}/{method}/identities/{{identityId}}") for method in AUTH_METHODS),
    )
    async def get_identity_auth_method(identityId: str, method: AuthMethod) -> dict[str, Any]:
        """Get how a machine identity authenticates with one auth method: TTLs,
        accessTokenTrustedIps, lockout settings and the method's own bindings.

        get-identity lists which methods the identity has. A kubernetes-auth
        tokenReviewerJwt is masked when INFISICAL_REDACT_SECRET_VALUES is enabled.
        """
        result = await client.request("GET", f"{AUTH}/{method}/identities/{identityId}")
        return redact(result, should_redact, CREDENTIAL_KEYS)

    @registry.tool(
        name="attach-identity-universal-auth",
        toolset="org",
        min_mode="admin",
        endpoints=(("POST", f"{UNIVERSAL_AUTH}/{{identityId}}"),),
    )
    async def attach_identity_universal_auth(
        identityId: str,
        clientSecretTrustedIps: Annotated[list[str] | None, TRUSTED_IPS] = None,
        accessTokenTrustedIps: Annotated[list[str] | None, TRUSTED_IPS] = None,
        accessTokenTTL: Annotated[int | None, SECONDS] = None,
        accessTokenMaxTTL: Annotated[int | None, SECONDS] = None,
        accessTokenNumUsesLimit: Annotated[int | None, Field(description="0 means unlimited.")] = None,
        accessTokenPeriod: Annotated[int | None, SECONDS] = None,
        lockoutEnabled: bool | None = None,
        lockoutThreshold: Annotated[int | None, LOCKOUT_THRESHOLD] = None,
        lockoutDurationSeconds: int | None = None,
        lockoutCounterResetSeconds: int | None = None,
    ) -> dict[str, Any]:
        """Attach universal auth (client id + client secret login) to a machine identity.

        clientSecretTrustedIps limits which source IPs may log in with a client
        secret; accessTokenTrustedIps limits which source IPs may use the issued
        access tokens. Infisical defaults both to any address. A list that leaves
        out the caller's IP makes every request fail with 403 "not allowed to
        access this resource from the current IP address".

        Create a client secret afterwards with create-identity-client-secret.
        """
        return await client.request(
            "POST",
            f"{UNIVERSAL_AUTH}/{identityId}",
            json={
                "clientSecretTrustedIps": _trusted_ips(clientSecretTrustedIps),
                "accessTokenTrustedIps": _trusted_ips(accessTokenTrustedIps),
                "accessTokenTTL": accessTokenTTL,
                "accessTokenMaxTTL": accessTokenMaxTTL,
                "accessTokenNumUsesLimit": accessTokenNumUsesLimit,
                "accessTokenPeriod": accessTokenPeriod,
                "lockoutEnabled": lockoutEnabled,
                "lockoutThreshold": lockoutThreshold,
                "lockoutDurationSeconds": lockoutDurationSeconds,
                "lockoutCounterResetSeconds": lockoutCounterResetSeconds,
            },
        )

    @registry.tool(
        name="update-identity-universal-auth",
        toolset="org",
        min_mode="admin",
        endpoints=(("PATCH", f"{UNIVERSAL_AUTH}/{{identityId}}"),),
    )
    async def update_identity_universal_auth(
        identityId: str,
        clientSecretTrustedIps: Annotated[list[str] | None, TRUSTED_IPS] = None,
        accessTokenTrustedIps: Annotated[list[str] | None, TRUSTED_IPS] = None,
        accessTokenTTL: Annotated[int | None, SECONDS] = None,
        accessTokenMaxTTL: Annotated[int | None, SECONDS] = None,
        accessTokenNumUsesLimit: Annotated[int | None, Field(description="0 means unlimited.")] = None,
        accessTokenPeriod: Annotated[int | None, SECONDS] = None,
        lockoutEnabled: bool | None = None,
        lockoutThreshold: Annotated[int | None, LOCKOUT_THRESHOLD] = None,
        lockoutDurationSeconds: int | None = None,
        lockoutCounterResetSeconds: int | None = None,
    ) -> dict[str, Any]:
        """Update a machine identity's universal auth settings. Only supplied fields change.

        A trusted-IP list, when sent, replaces that whole list. clientSecretTrustedIps
        limits which source IPs may log in with a client secret; accessTokenTrustedIps
        limits which source IPs may use the issued access tokens. A list that leaves
        out the caller's IP makes every request fail with 403 "not allowed to access
        this resource from the current IP address" - including this server's own, if
        it authenticates as this identity.
        """
        return await client.request(
            "PATCH",
            f"{UNIVERSAL_AUTH}/{identityId}",
            json={
                "clientSecretTrustedIps": _trusted_ips(clientSecretTrustedIps),
                "accessTokenTrustedIps": _trusted_ips(accessTokenTrustedIps),
                "accessTokenTTL": accessTokenTTL,
                "accessTokenMaxTTL": accessTokenMaxTTL,
                "accessTokenNumUsesLimit": accessTokenNumUsesLimit,
                "accessTokenPeriod": accessTokenPeriod,
                "lockoutEnabled": lockoutEnabled,
                "lockoutThreshold": lockoutThreshold,
                "lockoutDurationSeconds": lockoutDurationSeconds,
                "lockoutCounterResetSeconds": lockoutCounterResetSeconds,
            },
        )

    @registry.tool(
        name="revoke-identity-universal-auth",
        toolset="org",
        min_mode="admin",
        endpoints=(("DELETE", f"{UNIVERSAL_AUTH}/{{identityId}}"),),
    )
    async def revoke_identity_universal_auth(identityId: str) -> dict[str, Any]:
        """Remove universal auth from a machine identity.

        Nothing can log in with its client id and client secrets afterwards. If
        this server authenticates as this identity, it locks itself out.
        """
        return await client.request("DELETE", f"{UNIVERSAL_AUTH}/{identityId}")

    @registry.tool(
        name="list-identity-client-secrets",
        toolset="org",
        min_mode="read-only",
        endpoints=(("GET", f"{UNIVERSAL_AUTH}/{{identityId}}/client-secrets"),),
    )
    async def list_identity_client_secrets(identityId: str) -> dict[str, Any]:
        """List a machine identity's universal-auth client secrets: prefix, usage,
        TTL and revocation state. The secrets themselves are never returned."""
        return await client.request("GET", f"{UNIVERSAL_AUTH}/{identityId}/client-secrets")

    @registry.tool(
        name="get-identity-client-secret",
        toolset="org",
        min_mode="read-only",
        endpoints=(("GET", f"{UNIVERSAL_AUTH}/{{identityId}}/client-secrets/{{clientSecretId}}"),),
    )
    async def get_identity_client_secret(identityId: str, clientSecretId: str) -> dict[str, Any]:
        """Get one client secret's metadata. The secret itself is never returned."""
        return await client.request("GET", f"{UNIVERSAL_AUTH}/{identityId}/client-secrets/{clientSecretId}")

    @registry.tool(
        name="create-identity-client-secret",
        toolset="org",
        min_mode="admin",
        endpoints=(("POST", f"{UNIVERSAL_AUTH}/{{identityId}}/client-secrets"),),
    )
    async def create_identity_client_secret(
        identityId: str,
        description: str | None = None,
        numUsesLimit: Annotated[int | None, Field(description="Logins allowed; 0 means unlimited.")] = None,
        ttl: Annotated[int | None, Field(description="Lifetime in seconds; 0 means it never expires.")] = None,
    ) -> dict[str, Any]:
        """Create a universal-auth client secret, a login credential for the identity.

        The response carries the clientSecret, and Infisical never shows it again.
        It is masked when INFISICAL_REDACT_SECRET_VALUES is enabled, which leaves
        the new secret unusable: revoke it and create one outside this server then.
        """
        result = await client.request(
            "POST",
            f"{UNIVERSAL_AUTH}/{identityId}/client-secrets",
            json={"description": description, "numUsesLimit": numUsesLimit, "ttl": ttl},
        )
        return redact(result, should_redact, CREDENTIAL_KEYS)

    @registry.tool(
        name="revoke-identity-client-secret",
        toolset="org",
        min_mode="admin",
        endpoints=(("POST", f"{UNIVERSAL_AUTH}/{{identityId}}/client-secrets/{{clientSecretId}}/revoke"),),
    )
    async def revoke_identity_client_secret(identityId: str, clientSecretId: str) -> dict[str, Any]:
        """Revoke a client secret. Irreversible: nothing can log in with it afterwards."""
        return await client.request("POST", f"{UNIVERSAL_AUTH}/{identityId}/client-secrets/{clientSecretId}/revoke")

    @registry.tool(
        name="clear-identity-auth-lockouts",
        toolset="org",
        min_mode="admin",
        endpoints=tuple(
            ("POST", f"{AUTH}/{method}/identities/{{identityId}}/clear-lockouts") for method in LOCKOUT_METHODS
        ),
    )
    async def clear_identity_auth_lockouts(
        identityId: str,
        method: LockoutMethod = "universal-auth",
    ) -> dict[str, Any]:
        """Lift the lockout that repeated failed logins put on an identity's auth method,
        so it can log in again before the lockout expires."""
        return await client.request("POST", f"{AUTH}/{method}/identities/{identityId}/clear-lockouts")

    @registry.tool(
        name="list-identity-tokens",
        toolset="org",
        min_mode="read-only",
        endpoints=(("GET", f"{AUTH}/token-auth/identities/{{identityId}}/tokens"),),
    )
    async def list_identity_tokens(
        identityId: str, offset: int | None = None, limit: int | None = None
    ) -> dict[str, Any]:
        """List the token-auth access tokens issued to a machine identity: name, usage
        and revocation state. The tokens themselves are never returned."""
        return await client.request(
            "GET", f"{AUTH}/token-auth/identities/{identityId}/tokens", params={"offset": offset, "limit": limit}
        )

    @registry.tool(
        name="create-identity-token",
        toolset="org",
        min_mode="admin",
        endpoints=(("POST", f"{AUTH}/token-auth/identities/{{identityId}}/tokens"),),
    )
    async def create_identity_token(identityId: str, name: str | None = None) -> dict[str, Any]:
        """Issue a token-auth access token for a machine identity that has token auth attached.

        The response carries the accessToken, a live credential with the
        identity's full access. It is masked when INFISICAL_REDACT_SECRET_VALUES
        is enabled, which leaves the new token unusable: revoke it then.
        """
        result = await client.request("POST", f"{AUTH}/token-auth/identities/{identityId}/tokens", json={"name": name})
        return redact(result, should_redact, CREDENTIAL_KEYS)

    @registry.tool(
        name="revoke-identity-token",
        toolset="org",
        min_mode="admin",
        endpoints=(("POST", f"{AUTH}/token-auth/tokens/{{tokenId}}/revoke"),),
    )
    async def revoke_identity_token(tokenId: str) -> dict[str, Any]:
        """Revoke a token-auth access token. Irreversible: it stops working at once."""
        return await client.request("POST", f"{AUTH}/token-auth/tokens/{tokenId}/revoke")
