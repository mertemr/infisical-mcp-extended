"""Dynamic secrets, their leases, and secret rotations.

Every dynamic-secret endpoint identifies the project by SLUG, not id. That is
Infisical's API, not a choice made here.
"""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field

from ..redaction import LEASE_CREDENTIAL_KEYS, SECRET_VALUE_KEYS, redact
from ..registry import ToolRegistry

BASE = "/api/v1/dynamic-secrets"

PROJECT_SLUG = Field(
    description="Project SLUG, not its id. list-projects returns the slug of each project."
)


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
                    "existing one with list-dynamic-secrets."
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
        return redact(
            result, should_redact, SECRET_VALUE_KEYS | LEASE_CREDENTIAL_KEYS
        )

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
        name="list-secret-rotations",
        toolset="secrets",
        min_mode="read-only",
        endpoints=(("GET", "/api/v2/secret-rotations"),),
    )
    async def list_secret_rotations(projectId: str) -> dict[str, Any]:
        """List the configured secret rotations in a project.

        Unlike the dynamic-secret tools, this one takes the project id.
        """
        return await client.request(
            "GET", "/api/v2/secret-rotations", params={"projectId": projectId}
        )
