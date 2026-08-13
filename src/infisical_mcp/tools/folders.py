"""Folders, secret imports and project tags."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field

from ..registry import ToolRegistry


def register(registry: ToolRegistry) -> None:
    client = registry.client

    @registry.tool(
        name="list-folders",
        toolset="secrets",
        min_mode="read-only",
        endpoints=(("GET", "/api/v2/folders"),),
    )
    async def list_folders(
        projectId: str,
        environment: str,
        path: str = "/",
        recursive: bool = False,
    ) -> dict[str, Any]:
        """List the folders at a path in a project environment."""
        return await client.request(
            "GET",
            "/api/v2/folders",
            params={
                "projectId": projectId,
                "environment": environment,
                "path": path,
                "recursive": str(recursive).lower(),
            },
        )

    @registry.tool(
        name="create-folder",
        toolset="secrets",
        min_mode="write",
        endpoints=(("POST", "/api/v2/folders"),),
    )
    async def create_folder(
        projectId: str,
        environment: str,
        name: str,
        path: Annotated[str, Field(description="Parent path the folder is created under.")] = "/",
        description: str | None = None,
    ) -> dict[str, Any]:
        """Create a folder in a project environment."""
        return await client.request(
            "POST",
            "/api/v2/folders",
            json={
                "projectId": projectId,
                "environment": environment,
                "name": name,
                "path": path,
                "description": description,
            },
        )

    @registry.tool(
        name="update-folder",
        toolset="secrets",
        min_mode="write",
        endpoints=(("PATCH", "/api/v2/folders/{folderId}"),),
    )
    async def update_folder(
        projectId: str,
        environment: str,
        folderId: str,
        name: Annotated[
            str,
            Field(description="Required by the API even when only the description changes."),
        ],
        path: str = "/",
        description: str | None = None,
    ) -> dict[str, Any]:
        """Rename a folder or change its description."""
        return await client.request(
            "PATCH",
            f"/api/v2/folders/{folderId}",
            json={
                "projectId": projectId,
                "environment": environment,
                "name": name,
                "path": path,
                "description": description,
            },
        )

    @registry.tool(
        name="delete-folder",
        toolset="secrets",
        min_mode="write",
        endpoints=(("DELETE", "/api/v2/folders/{folderIdOrName}"),),
    )
    async def delete_folder(
        projectId: str,
        environment: str,
        folderIdOrName: str,
        path: str = "/",
        forceDelete: Annotated[
            bool | None, Field(description="Delete even when the folder is not empty.")
        ] = None,
    ) -> dict[str, Any]:
        """Delete a folder and the secrets inside it."""
        return await client.request(
            "DELETE",
            f"/api/v2/folders/{folderIdOrName}",
            json={
                "projectId": projectId,
                "environment": environment,
                "path": path,
                "forceDelete": forceDelete,
            },
        )

    @registry.tool(
        name="list-secret-imports",
        toolset="secrets",
        min_mode="read-only",
        endpoints=(("GET", "/api/v2/secret-imports"),),
    )
    async def list_secret_imports(
        projectId: str, environment: str, path: str = "/"
    ) -> dict[str, Any]:
        """List the secret imports pulling secrets into a path."""
        return await client.request(
            "GET",
            "/api/v2/secret-imports",
            params={"projectId": projectId, "environment": environment, "path": path},
        )

    @registry.tool(
        name="create-secret-import",
        toolset="secrets",
        min_mode="write",
        endpoints=(("POST", "/api/v2/secret-imports"),),
    )
    async def create_secret_import(
        projectId: str,
        environment: Annotated[str, Field(description="Environment that receives the secrets.")],
        importFromEnvironment: Annotated[
            str, Field(description="Environment the secrets are pulled from.")
        ],
        importFromPath: Annotated[
            str, Field(description="Path the secrets are pulled from.")
        ] = "/",
        path: Annotated[str, Field(description="Path that receives the secrets.")] = "/",
        isReplication: Annotated[
            bool | None,
            Field(description="Copy the secrets instead of referencing them live."),
        ] = None,
    ) -> dict[str, Any]:
        """Import secrets from another environment or path into this one."""
        return await client.request(
            "POST",
            "/api/v2/secret-imports",
            json={
                "projectId": projectId,
                "environment": environment,
                "path": path,
                "import": {
                    "environment": importFromEnvironment,
                    "path": importFromPath,
                },
                "isReplication": isReplication,
            },
        )

    @registry.tool(
        name="delete-secret-import",
        toolset="secrets",
        min_mode="write",
        endpoints=(("DELETE", "/api/v2/secret-imports/{secretImportId}"),),
    )
    async def delete_secret_import(
        projectId: str, environment: str, secretImportId: str, path: str = "/"
    ) -> dict[str, Any]:
        """Remove a secret import."""
        return await client.request(
            "DELETE",
            f"/api/v2/secret-imports/{secretImportId}",
            json={"projectId": projectId, "environment": environment, "path": path},
        )

    @registry.tool(
        name="list-project-tags",
        toolset="secrets",
        min_mode="read-only",
        endpoints=(("GET", "/api/v1/projects/{projectId}/tags"),),
    )
    async def list_project_tags(projectId: str) -> dict[str, Any]:
        """List a project's secret tags."""
        return await client.request("GET", f"/api/v1/projects/{projectId}/tags")

    @registry.tool(
        name="create-project-tag",
        toolset="secrets",
        min_mode="write",
        endpoints=(("POST", "/api/v1/projects/{projectId}/tags"),),
    )
    async def create_project_tag(
        projectId: str,
        slug: str,
        color: Annotated[
            str, Field(description="Hex colour such as '#ff0000'. The API has no default.")
        ],
    ) -> dict[str, Any]:
        """Create a secret tag in a project."""
        return await client.request(
            "POST", f"/api/v1/projects/{projectId}/tags", json={"slug": slug, "color": color}
        )

    @registry.tool(
        name="delete-project-tag",
        toolset="secrets",
        min_mode="write",
        endpoints=(("DELETE", "/api/v1/projects/{projectId}/tags/{tagId}"),),
    )
    async def delete_project_tag(projectId: str, tagId: str) -> dict[str, Any]:
        """Delete a secret tag."""
        return await client.request(
            "DELETE", f"/api/v1/projects/{projectId}/tags/{tagId}"
        )
