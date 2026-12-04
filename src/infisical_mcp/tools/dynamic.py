"""Dynamic secrets and their leases.

Every dynamic-secret endpoint identifies the project by SLUG, not id. That is
Infisical's API, not a choice made here.
"""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field

from ..redaction import LEASE_CREDENTIAL_KEYS, SECRET_VALUE_KEYS, redact
from ..registry import ToolRegistry

BASE = "/api/v1/dynamic-secrets"

PROJECT_SLUG = Field(description="Project SLUG, not its id. list-projects returns the slug of each project.")

# A dynamic secret's provider `inputs` hold the credentials it mints leases with
# (a database admin password, a cloud access key), in provider-specific shapes.
PROVIDER_INPUT_KEYS = frozenset({"inputs"})


def register(registry: ToolRegistry) -> None:
    client = registry.client
    should_redact = registry.config.redact_secret_values

    @registry.tool(
        name="list-dynamic-secrets",
        toolset="secrets",
        min_mode="read-only",
        endpoints=(("GET", BASE),),
    )
    async def list_dynamic_secrets(
        projectSlug: Annotated[str, PROJECT_SLUG],
        environmentSlug: str,
        path: str = "/",
    ) -> dict[str, Any]:
        """List the dynamic secrets configured in a project environment."""
        return await client.request(
            "GET",
            BASE,
            params={
                "projectSlug": projectSlug,
                "environmentSlug": environmentSlug,
                "path": path,
            },
        )

    @registry.tool(
        name="create-dynamic-secret",
        toolset="secrets",
        min_mode="write",
        endpoints=(("POST", BASE),),
    )
    async def create_dynamic_secret(
        projectSlug: Annotated[str, PROJECT_SLUG],
        environmentSlug: str,
        name: str,
        defaultTTL: Annotated[str, Field(description="Lease lifetime, e.g. '1h' or '30m'.")],
        provider: Annotated[
            dict[str, Any],
            Field(
                description=(
                    "Provider configuration, shaped as {'type': ..., 'inputs': {...}}. "
                    "Shapes differ per provider (postgres, aws-iam, kubernetes, …); "
                    "see Infisical's dynamic secret documentation, or inspect an "
                    "existing one with get-dynamic-secret."
                )
            ),
        ],
        maxTTL: str | None = None,
        path: str = "/",
        metadata: list[dict[str, Any]] | None = None,
        usernameTemplate: str | None = None,
    ) -> dict[str, Any]:
        """Create a dynamic secret that mints short-lived credentials on demand."""
        return await client.request(
            "POST",
            BASE,
            json={
                "projectSlug": projectSlug,
                "environmentSlug": environmentSlug,
                "name": name,
                "provider": provider,
                "defaultTTL": defaultTTL,
                "maxTTL": maxTTL,
                "path": path,
                "metadata": metadata,
                "usernameTemplate": usernameTemplate,
            },
        )

    @registry.tool(
        name="get-dynamic-secret",
        toolset="secrets",
        min_mode="read-only",
        endpoints=(("GET", f"{BASE}/{{name}}"),),
    )
    async def get_dynamic_secret(
        projectSlug: Annotated[str, PROJECT_SLUG],
        environmentSlug: str,
        name: str,
        path: str = "/",
    ) -> dict[str, Any]:
        """Get one dynamic secret with its TTLs and provider configuration.

        The provider inputs carry the credentials leases are minted with. They
        are masked when INFISICAL_REDACT_SECRET_VALUES is enabled.
        """
        result = await client.request(
            "GET",
            f"{BASE}/{name}",
            params={"projectSlug": projectSlug, "environmentSlug": environmentSlug, "path": path},
        )
        return redact(result, should_redact, PROVIDER_INPUT_KEYS)

    @registry.tool(
        name="update-dynamic-secret",
        toolset="secrets",
        min_mode="write",
        endpoints=(("PATCH", f"{BASE}/{{name}}"),),
    )
    async def update_dynamic_secret(
        projectSlug: Annotated[str, PROJECT_SLUG],
        environmentSlug: str,
        name: str,
        path: str = "/",
        newName: str | None = None,
        defaultTTL: str | None = None,
        maxTTL: str | None = None,
        inputs: Annotated[
            dict[str, Any] | None,
            Field(description="Partial provider configuration, merged into the stored one."),
        ] = None,
        metadata: list[dict[str, Any]] | None = None,
        usernameTemplate: str | None = None,
    ) -> dict[str, Any]:
        """Update a dynamic secret. Only supplied fields change.

        metadata, when given, replaces the whole metadata list. Provider inputs in
        the response are masked when INFISICAL_REDACT_SECRET_VALUES is enabled.
        """
        changes = {
            "newName": newName,
            "defaultTTL": defaultTTL,
            "maxTTL": maxTTL,
            "inputs": inputs,
            "metadata": metadata,
            "usernameTemplate": usernameTemplate,
        }
        result = await client.request(
            "PATCH",
            f"{BASE}/{name}",
            json={
                "projectSlug": projectSlug,
                "environmentSlug": environmentSlug,
                "path": path,
                # The client only drops top-level Nones; a null maxTTL or
                # usernameTemplate inside `data` would clear the stored value.
                "data": {key: value for key, value in changes.items() if value is not None},
            },
        )
        return redact(result, should_redact, PROVIDER_INPUT_KEYS)

    @registry.tool(
        name="delete-dynamic-secret",
        toolset="secrets",
        min_mode="write",
        endpoints=(("DELETE", f"{BASE}/{{name}}"),),
    )
    async def delete_dynamic_secret(
        projectSlug: Annotated[str, PROJECT_SLUG],
        environmentSlug: str,
        name: str,
        path: str = "/",
        isForced: Annotated[
            bool | None,
            Field(description="Delete even when leases cannot be revoked at the provider."),
        ] = None,
    ) -> dict[str, Any]:
        """Delete a dynamic secret and revoke its outstanding leases."""
        return await client.request(
            "DELETE",
            f"{BASE}/{name}",
            json={
                "projectSlug": projectSlug,
                "environmentSlug": environmentSlug,
                "path": path,
                "isForced": isForced,
            },
        )

    @registry.tool(
        name="create-dynamic-secret-lease",
        toolset="secrets",
        min_mode="write",
        endpoints=(("POST", f"{BASE}/leases"),),
    )
    async def create_dynamic_secret_lease(
        projectSlug: Annotated[str, PROJECT_SLUG],
        environmentSlug: str,
        dynamicSecretName: str,
        ttl: str | None = None,
        path: str = "/",
        config: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Mint a short-lived credential from a dynamic secret.

        The response contains live credentials. They are masked when
        INFISICAL_REDACT_SECRET_VALUES is enabled.
        """
        result = await client.request(
            "POST",
            f"{BASE}/leases",
            json={
                "projectSlug": projectSlug,
                "environmentSlug": environmentSlug,
                "dynamicSecretName": dynamicSecretName,
                "ttl": ttl,
                "path": path,
                "config": config,
            },
        )
        # A lease's credentials arrive in an untyped `data`/`config` container, not
        # under a scalar key, so the default secretValue-only mask would miss them.
        return redact(result, should_redact, SECRET_VALUE_KEYS | LEASE_CREDENTIAL_KEYS)

    @registry.tool(
        name="revoke-dynamic-secret-lease",
        toolset="secrets",
        min_mode="write",
        endpoints=(("DELETE", f"{BASE}/leases/{{leaseId}}"),),
    )
    async def revoke_dynamic_secret_lease(
        projectSlug: Annotated[str, PROJECT_SLUG],
        environmentSlug: str,
        leaseId: str,
        path: str = "/",
        isForced: bool | None = None,
    ) -> dict[str, Any]:
        """Revoke a leased credential before it expires."""
        return await client.request(
            "DELETE",
            f"{BASE}/leases/{leaseId}",
            json={
                "projectSlug": projectSlug,
                "environmentSlug": environmentSlug,
                "path": path,
                "isForced": isForced,
            },
        )

    @registry.tool(
        name="list-dynamic-secret-leases",
        toolset="secrets",
        min_mode="read-only",
        endpoints=(("GET", f"{BASE}/{{name}}/leases"),),
    )
    async def list_dynamic_secret_leases(
        projectSlug: Annotated[str, PROJECT_SLUG],
        environmentSlug: str,
        name: Annotated[str, Field(description="Dynamic secret name.")],
        path: str = "/",
    ) -> dict[str, Any]:
        """List the outstanding leases of a dynamic secret, with their expiry."""
        result = await client.request(
            "GET",
            f"{BASE}/{name}/leases",
            params={"projectSlug": projectSlug, "environmentSlug": environmentSlug, "path": path},
        )
        return redact(result, should_redact, LEASE_CREDENTIAL_KEYS)

    @registry.tool(
        name="get-dynamic-secret-lease",
        toolset="secrets",
        min_mode="read-only",
        endpoints=(("GET", f"{BASE}/leases/{{leaseId}}"),),
    )
    async def get_dynamic_secret_lease(
        projectSlug: Annotated[str, PROJECT_SLUG],
        environmentSlug: str,
        leaseId: str,
        path: str = "/",
    ) -> dict[str, Any]:
        """Get one lease with its expiry and the dynamic secret it belongs to.

        The lease config is masked when INFISICAL_REDACT_SECRET_VALUES is enabled.
        """
        result = await client.request(
            "GET",
            f"{BASE}/leases/{leaseId}",
            params={"projectSlug": projectSlug, "environmentSlug": environmentSlug, "path": path},
        )
        return redact(result, should_redact, LEASE_CREDENTIAL_KEYS)

    @registry.tool(
        name="renew-dynamic-secret-lease",
        toolset="secrets",
        min_mode="write",
        endpoints=(("POST", f"{BASE}/leases/{{leaseId}}/renew"),),
    )
    async def renew_dynamic_secret_lease(
        projectSlug: Annotated[str, PROJECT_SLUG],
        environmentSlug: str,
        leaseId: str,
        ttl: Annotated[
            str | None,
            Field(description="Added to the current expiry, e.g. '1h'. The total cannot exceed the maxTTL."),
        ] = None,
        path: str = "/",
    ) -> dict[str, Any]:
        """Extend a lease's expiry so its credential stays valid longer."""
        result = await client.request(
            "POST",
            f"{BASE}/leases/{leaseId}/renew",
            json={
                "projectSlug": projectSlug,
                "environmentSlug": environmentSlug,
                "ttl": ttl,
                "path": path,
            },
        )
        return redact(result, should_redact, LEASE_CREDENTIAL_KEYS)
