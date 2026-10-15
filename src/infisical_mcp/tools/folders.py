"""Folders, secret imports and project tags."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field

from ..registry import ToolRegistry


class FolderUpdate(BaseModel):
    """One folder in a batch update."""

    model_config = ConfigDict(extra="forbid")

    id: str
    environment: str
    name: str = Field(description="New name. Required even when only the description changes.")
    path: str = "/"
    description: str | None = None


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
        name="get-folder",
        toolset="secrets",
        min_mode="read-only",
        endpoints=(("GET", "/api/v2/folders/{id}"),),
    )
    async def get_folder(folderId: str) -> dict[str, Any]:
        """Get a folder by id, with its environment and full path."""
        return await client.request("GET", f"/api/v2/folders/{folderId}")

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
        name="update-folders-batch",
        toolset="secrets",
        min_mode="write",
        endpoints=(("PATCH", "/api/v2/folders/batch"),),
    )
    async def update_folders_batch(projectId: str, folders: list[FolderUpdate]) -> dict[str, Any]:
        """Rename several folders, or change their descriptions, in one request."""
        return await client.request(
            "PATCH",
            "/api/v2/folders/batch",
            json={
                "projectId": projectId,
                "folders": [f if isinstance(f, dict) else f.model_dump(exclude_none=True) for f in folders],
            },
        )

    @registry.tool(
        name="move-folder",
        toolset="secrets",
        min_mode="write",
        endpoints=(("POST", "/api/v2/folders/move"),),
    )
    async def move_folder(
        projectId: str,
        folderId: str,
        destinationEnvironment: Annotated[str, Field(description="Environment slug; may be the current one.")],
        destinationPath: str = "/",
    ) -> dict[str, Any]:
        """Move a folder and the static secrets inside it to another path,
        optionally in another environment.

        Access follows the secrets: whoever can read the destination path can
        read them afterwards, and whoever could only read the source loses them.
        """
        return await client.request(
            "POST",
            "/api/v2/folders/move",
            json={
                "projectId": projectId,
                "folderId": folderId,
                "destinationEnvironment": destinationEnvironment,
                "destinationPath": destinationPath,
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
        forceDelete: Annotated[bool | None, Field(description="Delete even when the folder is not empty.")] = None,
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
    async def list_secret_imports(projectId: str, environment: str, path: str = "/") -> dict[str, Any]:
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
        importFromEnvironment: Annotated[str, Field(description="Environment the secrets are pulled from.")],
        importFromPath: Annotated[str, Field(description="Path the secrets are pulled from.")] = "/",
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
        name="update-secret-import",
        toolset="secrets",
        min_mode="write",
        endpoints=(("PATCH", "/api/v2/secret-imports/{secretImportId}"),),
    )
    async def update_secret_import(
        projectId: str,
        environment: Annotated[str, Field(description="Environment that receives the secrets.")],
        secretImportId: str,
        path: Annotated[str, Field(description="Path that receives the secrets.")] = "/",
        importFromEnvironment: Annotated[str | None, Field(description="New environment to pull from.")] = None,
        importFromPath: Annotated[str | None, Field(description="New path to pull from.")] = None,
        position: Annotated[int | None, Field(description="New position; the lowest number is listed first.")] = None,
    ) -> dict[str, Any]:
        """Change where a secret import pulls from, or its position. Only supplied fields change."""
        changes = {"environment": importFromEnvironment, "path": importFromPath, "position": position}
        return await client.request(
            "PATCH",
            f"/api/v2/secret-imports/{secretImportId}",
            json={
                "projectId": projectId,
                "environment": environment,
                "path": path,
                # The client drops None only at the top level, and `import` rejects nulls.
                "import": {key: value for key, value in changes.items() if value is not None},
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
        name="get-project-tag-by-slug",
        toolset="secrets",
        min_mode="read-only",
        endpoints=(("GET", "/api/v1/projects/{projectId}/tags/slug/{tagSlug}"),),
    )
    async def get_project_tag_by_slug(projectId: str, tagSlug: str) -> dict[str, Any]:
        """Get a secret tag by its slug."""
        return await client.request("GET", f"/api/v1/projects/{projectId}/tags/slug/{tagSlug}")

    @registry.tool(
        name="create-project-tag",
        toolset="secrets",
        min_mode="write",
        endpoints=(("POST", "/api/v1/projects/{projectId}/tags"),),
    )
    async def create_project_tag(
        projectId: str,
        slug: str,
        color: Annotated[str, Field(description="Hex colour such as '#ff0000'. The API has no default.")],
    ) -> dict[str, Any]:
        """Create a secret tag in a project."""
        return await client.request("POST", f"/api/v1/projects/{projectId}/tags", json={"slug": slug, "color": color})

    @registry.tool(
        name="update-project-tag",
        toolset="secrets",
        min_mode="write",
        endpoints=(("PATCH", "/api/v1/projects/{projectId}/tags/{tagId}"),),
    )
    async def update_project_tag(
        projectId: str,
        tagId: str,
        slug: Annotated[str, Field(description="Required by the API even when only the colour changes.")],
        color: Annotated[str, Field(description="Hex colour. Required by the API even when only the slug changes.")],
    ) -> dict[str, Any]:
        """Rename a secret tag or change its colour."""
        return await client.request(
            "PATCH", f"/api/v1/projects/{projectId}/tags/{tagId}", json={"slug": slug, "color": color}
        )

    @registry.tool(
        name="delete-project-tag",
        toolset="secrets",
        min_mode="write",
        endpoints=(("DELETE", "/api/v1/projects/{projectId}/tags/{tagId}"),),
    )
    async def delete_project_tag(projectId: str, tagId: str) -> dict[str, Any]:
        """Delete a secret tag."""
        return await client.request("DELETE", f"/api/v1/projects/{projectId}/tags/{tagId}")
