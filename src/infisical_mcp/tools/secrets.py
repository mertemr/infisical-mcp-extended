"""Secret CRUD on the v4 API, with optional value redaction."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field

from ..redaction import redact
from ..registry import ToolRegistry

BASE = "/api/v4/secrets"


def register(registry: ToolRegistry) -> None:
    client = registry.client
    should_redact = registry.config.redact_secret_values

    @registry.tool(
        name="list-secrets",
        toolset="secrets",
        min_mode="read-only",
        endpoints=(("GET", BASE),),
    )
    async def list_secrets(
        projectId: str,
        environmentSlug: Annotated[str, Field(description="Environment slug, e.g. 'prod'.")],
        secretPath: str = "/",
        expandSecretReferences: bool = True,
        includeImports: bool = True,
        recursive: Annotated[
            bool, Field(description="Include secrets in nested folders.")
        ] = False,
        tagSlugs: list[str] | None = None,
    ) -> dict[str, Any]:
        """List the secrets in a project environment and path."""
        result = await client.request(
            "GET",
            BASE,
            params={
                "projectId": projectId,
                "environment": environmentSlug,
                "secretPath": secretPath,
                "expandSecretReferences": str(expandSecretReferences).lower(),
                "includeImports": str(includeImports).lower(),
                "recursive": str(recursive).lower(),
                "tagSlugs": ",".join(tagSlugs) if tagSlugs else None,
            },
        )
        return redact(result, should_redact)

    @registry.tool(
        name="get-secret",
        toolset="secrets",
        min_mode="read-only",
        endpoints=(("GET", f"{BASE}/{{secretName}}"),),
    )
    async def get_secret(
        projectId: str,
        environmentSlug: str,
        secretName: str,
        secretPath: str = "/",
        expandSecretReferences: bool = True,
        includeImports: Annotated[
            bool,
            Field(
                description=(
                    "When the secret is absent, fall back to a matching secret "
                    "reachable through a secret import."
                )
            ),
        ] = True,
        version: Annotated[int | None, Field(description="Fetch a specific version.")] = None,
    ) -> dict[str, Any]:
        """Get one secret by name."""
        result = await client.request(
            "GET",
            f"{BASE}/{secretName}",
            params={
                "projectId": projectId,
                "environment": environmentSlug,
                "secretPath": secretPath,
                "expandSecretReferences": str(expandSecretReferences).lower(),
                "includeImports": str(includeImports).lower(),
                "version": version,
            },
        )
        return redact(result, should_redact)

    @registry.tool(
        name="create-secret",
        toolset="secrets",
        min_mode="write",
        endpoints=(("POST", f"{BASE}/{{secretName}}"),),
    )
    async def create_secret(
        projectId: str,
        environmentSlug: str,
        secretName: str,
        secretValue: str | None = None,
        secretPath: str = "/",
        secretComment: str | None = None,
        tagIds: list[str] | None = None,
    ) -> dict[str, Any]:
        """Create a secret. An omitted value creates an empty secret."""
        return await client.request(
            "POST",
            f"{BASE}/{secretName}",
            json={
                "projectId": projectId,
                "environment": environmentSlug,
                "secretPath": secretPath,
                "secretValue": secretValue if secretValue is not None else "",
                "secretComment": secretComment,
                "tagIds": tagIds,
            },
        )

    @registry.tool(
        name="update-secret",
        toolset="secrets",
        min_mode="write",
        endpoints=(("PATCH", f"{BASE}/{{secretName}}"),),
    )
    async def update_secret(
        projectId: str,
        environmentSlug: str,
        secretName: str,
        secretValue: str | None = None,
        newSecretName: Annotated[
            str | None, Field(description="Rename the secret to this.")
        ] = None,
        secretPath: str = "/",
        secretComment: str | None = None,
        tagIds: list[str] | None = None,
    ) -> dict[str, Any]:
        """Update a secret's value, name, comment or tags. Only supplied fields change."""
        return await client.request(
            "PATCH",
            f"{BASE}/{secretName}",
            json={
                "projectId": projectId,
                "environment": environmentSlug,
                "secretPath": secretPath,
                "secretValue": secretValue,
                "newSecretName": newSecretName,
                "secretComment": secretComment,
                "tagIds": tagIds,
            },
        )

    @registry.tool(
        name="delete-secret",
        toolset="secrets",
        min_mode="write",
        endpoints=(("DELETE", f"{BASE}/{{secretName}}"),),
    )
    async def delete_secret(
        projectId: str,
        environmentSlug: str,
        secretName: str,
        secretPath: str = "/",
    ) -> dict[str, Any]:
        """Delete a secret."""
        return await client.request(
            "DELETE",
            f"{BASE}/{secretName}",
            json={
                "projectId": projectId,
                "environment": environmentSlug,
                "secretPath": secretPath,
            },
        )
