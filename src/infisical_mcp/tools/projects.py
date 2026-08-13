"""Project lifecycle and settings."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import Field

from ..registry import ToolRegistry

ProjectType = Literal["secret-manager", "cert-manager", "kms", "ssh"]


def register(registry: ToolRegistry) -> None:
    client = registry.client

    @registry.tool(
        name="list-projects",
        toolset="core",
        min_mode="read-only",
        endpoints=(("GET", "/api/v1/projects"),),
    )
    async def list_projects(
        type: Annotated[
            Literal["secret-manager", "cert-manager", "kms", "ssh", "all"],
            Field(description="Filter by project type. 'all' returns every project."),
        ] = "all",
        includeRoles: Annotated[
            bool, Field(description="Include each project's roles in the response.")
        ] = False,
    ) -> dict[str, Any]:
        """List every project this identity can reach, with ids, slugs and environments."""
        return await client.request(
            "GET",
            "/api/v1/projects",
            params={
                "type": None if type == "all" else type,
                "includeRoles": "true" if includeRoles else None,
            },
        )

    @registry.tool(
        name="get-project",
        toolset="core",
        min_mode="read-only",
        endpoints=(("GET", "/api/v1/projects/{projectId}"),),
    )
    async def get_project(projectId: str) -> dict[str, Any]:
        """Get one project with its settings and environments."""
        return await client.request("GET", f"/api/v1/projects/{projectId}")

    @registry.tool(
        name="create-project",
        toolset="core",
        min_mode="write",
        endpoints=(("POST", "/api/v1/projects"),),
    )
    async def create_project(
        projectName: str,
        type: Annotated[
            ProjectType,
            Field(description="Project type. Ask the user to confirm if unstated."),
        ],
        description: str | None = None,
        slug: str | None = None,
        projectTemplate: Annotated[
            str | None, Field(description="Name of a project template to apply.")
        ] = None,
        kmsKeyId: Annotated[
            str | None, Field(description="Defaults to Infisical's own KMS when omitted.")
        ] = None,
        shouldCreateDefaultEnvs: Annotated[
            bool | None, Field(description="Create dev/staging/prod automatically.")
        ] = None,
        hasDeleteProtection: bool | None = None,
    ) -> dict[str, Any]:
        """Create a project."""
        return await client.request(
            "POST",
            "/api/v1/projects",
            json={
                "projectName": projectName,
                "type": type,
                "projectDescription": description,
                "slug": slug,
                "template": projectTemplate,
                "kmsKeyId": kmsKeyId,
                "shouldCreateDefaultEnvs": shouldCreateDefaultEnvs,
                "hasDeleteProtection": hasDeleteProtection,
            },
        )

    @registry.tool(
        name="update-project",
        toolset="core",
        min_mode="admin",
        endpoints=(("PATCH", "/api/v1/projects/{projectId}"),),
    )
    async def update_project(
        projectId: str,
        name: str | None = None,
        description: str | None = None,
        slug: str | None = None,
        autoCapitalization: Annotated[
            bool | None, Field(description="Uppercase new secret keys automatically.")
        ] = None,
        hasDeleteProtection: Annotated[
            bool | None, Field(description="Block deletion of this project.")
        ] = None,
        enforceEncryptedSecretManagerSecretMetadata: bool | None = None,
        secretSharing: Annotated[
            bool | None, Field(description="Allow sharing secrets from this project.")
        ] = None,
        showSnapshotsLegacy: bool | None = None,
        secretDetectionIgnoreValues: list[str] | None = None,
        pitVersionLimit: Annotated[
            int | None, Field(description="How many point-in-time versions to retain.")
        ] = None,
    ) -> dict[str, Any]:
        """Update a project's name, slug or settings. Only supplied fields change."""
        return await client.request(
            "PATCH",
            f"/api/v1/projects/{projectId}",
            json={
                "name": name,
                "description": description,
                "slug": slug,
                "autoCapitalization": autoCapitalization,
                "hasDeleteProtection": hasDeleteProtection,
                "enforceEncryptedSecretManagerSecretMetadata": (
                    enforceEncryptedSecretManagerSecretMetadata
                ),
                "secretSharing": secretSharing,
                "showSnapshotsLegacy": showSnapshotsLegacy,
                "secretDetectionIgnoreValues": secretDetectionIgnoreValues,
                "pitVersionLimit": pitVersionLimit,
            },
        )

    @registry.tool(
        name="delete-project",
        toolset="core",
        min_mode="admin",
        endpoints=(("DELETE", "/api/v1/projects/{projectId}"),),
    )
    async def delete_project(projectId: str) -> dict[str, Any]:
        """Delete a project and everything in it. This cannot be undone.

        Fails if the project has delete protection enabled; clear it with
        update-project first, which is deliberate friction.
        """
        return await client.request("DELETE", f"/api/v1/projects/{projectId}")
