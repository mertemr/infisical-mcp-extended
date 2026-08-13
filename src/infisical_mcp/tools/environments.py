"""Project environments."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field

from ..registry import ToolRegistry


def register(registry: ToolRegistry) -> None:
    client = registry.client

    @registry.tool(
        name="list-environments",
        toolset="core",
        min_mode="read-only",
        endpoints=(("GET", "/api/v1/projects/{projectId}"),),
    )
    async def list_environments(projectId: str) -> dict[str, Any]:
        """List a project's environments with their ids, names, slugs and order."""
        project = await client.request("GET", f"/api/v1/projects/{projectId}")
        payload = project.get("project", project) if isinstance(project, dict) else {}
        return {"environments": payload.get("environments", [])}

    @registry.tool(
        name="create-environment",
        toolset="core",
        min_mode="write",
        endpoints=(("POST", "/api/v1/projects/{projectId}/environments"),),
    )
    async def create_environment(
        projectId: str,
        name: str,
        slug: Annotated[str, Field(description="Used in API calls, e.g. 'prod'.")],
        position: Annotated[
            int | None, Field(description="Display order; 1 is first.")
        ] = None,
    ) -> dict[str, Any]:
        """Create an environment in a project."""
        return await client.request(
            "POST",
            f"/api/v1/projects/{projectId}/environments",
            json={"name": name, "slug": slug, "position": position},
        )

    @registry.tool(
        name="update-environment",
        toolset="core",
        min_mode="admin",
        endpoints=(("PATCH", "/api/v1/projects/{projectId}/environments/{id}"),),
    )
    async def update_environment(
        projectId: str,
        id: Annotated[str, Field(description="Environment id, not its slug.")],
        name: str | None = None,
        slug: str | None = None,
        position: int | None = None,
    ) -> dict[str, Any]:
        """Rename an environment, change its slug, or move it in the display order.

        Changing a slug breaks anything referencing the old one.
        """
        return await client.request(
            "PATCH",
            f"/api/v1/projects/{projectId}/environments/{id}",
            json={"name": name, "slug": slug, "position": position},
        )

    @registry.tool(
        name="delete-environment",
        toolset="core",
        min_mode="admin",
        endpoints=(("DELETE", "/api/v1/projects/{projectId}/environments/{id}"),),
    )
    async def delete_environment(projectId: str, id: str) -> dict[str, Any]:
        """Delete an environment and every secret in it. This cannot be undone."""
        return await client.request(
            "DELETE", f"/api/v1/projects/{projectId}/environments/{id}"
        )
