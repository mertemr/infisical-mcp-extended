"""Project environments."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field

from ..registry import ToolRegistry


def register(registry: ToolRegistry) -> None:
    client = registry.client

    async def _environments(projectId: str) -> list[dict[str, Any]]:
        """The project's environments, as Infisical embeds them in the project payload."""
        project = await client.request("GET", f"/api/v1/projects/{projectId}")
        payload = project.get("project", project) if isinstance(project, dict) else {}
        return payload.get("environments") or []

    @registry.tool(
        name="list-environments",
        toolset="core",
        min_mode="read-only",
        endpoints=(("GET", "/api/v1/projects/{projectId}"),),
    )
    async def list_environments(projectId: str) -> dict[str, Any]:
        """List a project's environments with their ids, names, slugs and order."""
        return {"environments": await _environments(projectId)}

    @registry.tool(
        name="get-environment",
        toolset="core",
        min_mode="read-only",
        endpoints=(("GET", "/api/v1/projects/{projectId}/environments/{envId}"),),
    )
    async def get_environment(projectId: str, id: str) -> dict[str, Any]:
        """Get one environment of a project by its id."""
        return await client.request("GET", f"/api/v1/projects/{projectId}/environments/{id}")

    @registry.tool(
        name="get-environment-by-slug",
        toolset="core",
        min_mode="read-only",
        endpoints=(("GET", "/api/v1/projects/{projectId}/environments/slug/{envSlug}"),),
    )
    async def get_environment_by_slug(projectId: str, envSlug: str) -> dict[str, Any]:
        """Get one environment of a project by its slug, e.g. 'prod'."""
        return await client.request("GET", f"/api/v1/projects/{projectId}/environments/slug/{envSlug}")

    @registry.tool(
        name="create-environment",
        toolset="core",
        min_mode="write",
        endpoints=(
            ("POST", "/api/v1/projects/{projectId}/environments"),
            ("GET", "/api/v1/projects/{projectId}"),
        ),
    )
    async def create_environment(
        projectId: str,
        name: str,
        slug: Annotated[str, Field(description="Used in API calls, e.g. 'prod'.")],
        position: Annotated[
            int | None,
            Field(
                description=(
                    "Display order; 1 is first. Must not collide with an existing "
                    "environment's position — omit it to append at the end."
                )
            ),
        ] = None,
    ) -> dict[str, Any]:
        """Create a new environment in an Infisical project.

        Omit `position` to append the environment after the existing ones. If you
        pass a `position` that another environment already holds, the call is
        refused before anything is created and the message names the conflict and
        the next free slot — Infisical does not renumber the others for you, and
        two environments sharing a position give an unstable display order.
        """
        if position is not None:
            taken = {
                env.get("position"): env.get("slug") or env.get("name")
                for env in await _environments(projectId)
                if isinstance(env, dict)
            }
            if position in taken:
                free = max((p for p in taken if isinstance(p, int)), default=0) + 1
                raise ValueError(
                    f"position {position} is already held by environment "
                    f"{taken[position]!r}. Pass position={free} to append at the end, "
                    "omit position entirely, or move the existing environment first "
                    "with update-environment."
                )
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
        """Rename an environment, change its slug, or reorder it in an Infisical project.

        Updates one existing environment's name, slug or display position. Only the
        fields you pass change; the rest are left alone.

        Changing `slug` is the risky one: every secret reference, secret sync, CI
        variable and script that names the old slug breaks immediately. Prefer
        changing `name` when you only want a nicer label.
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
        """Delete an environment and every secret it holds from an Infisical project.

        Removes one environment together with its secrets, folders and secret
        imports. Current Infisical soft-deletes it and purges it after a grace
        period, during which restore-environment brings it back; older self-hosted
        instances delete it permanently, so treat this as irreversible.

        Anything reading that environment slug — a secret sync, a CI pipeline, an
        application at boot — starts failing as soon as it is gone. Call
        list-environments first to confirm you have the right `id`, which is the
        environment's id and not its slug.
        """
        return await client.request("DELETE", f"/api/v1/projects/{projectId}/environments/{id}")

    @registry.tool(
        name="restore-environment",
        toolset="core",
        min_mode="admin",
        endpoints=(("POST", "/api/v1/projects/{projectId}/environments/{id}/restore"),),
    )
    async def restore_environment(
        projectId: str,
        id: Annotated[
            str, Field(description="Id of the soft-deleted environment, from deletedEnvironments in get-project.")
        ],
    ) -> dict[str, Any]:
        """Restore a soft-deleted environment with its secrets, folders and imports.

        Only works before the grace period ends. Its secrets become readable again
        to everyone whose role covers the environment.
        """
        return await client.request("POST", f"/api/v1/projects/{projectId}/environments/{id}/restore")
