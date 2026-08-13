"""Project roles: the permission catalog and role CRUD."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field

from ..permissions import (
    PERMISSIONS_ARG_DESCRIPTION,
    describe_subjects,
    dump_permissions,
)
from ..registry import ToolRegistry

PERMISSIONS_FIELD = Field(description=PERMISSIONS_ARG_DESCRIPTION)


def register(registry: ToolRegistry) -> None:
    client = registry.client

    @registry.tool(
        name="describe-permission-subjects",
        toolset="core",
        min_mode="read-only",
    )
    async def describe_permission_subjects(
        subject: Annotated[
            str | None,
            Field(default=None, description="Limit the answer to one subject, e.g. 'secrets'."),
        ] = None,
    ) -> dict[str, Any]:
        """List the permission subjects, actions, condition keys and operators
        available for Infisical project roles.

        Returns every subject with its valid actions, the condition keys it accepts
        and the operators valid per key, and whether it supports inverted (deny)
        rules. A subject with a superseded action also carries a `legacyActions`
        entry explaining what to use instead — `secrets.read`, for instance, is
        equivalent to granting both `describeSecret` and `readValue`, so it exposes
        values and is the wrong choice for a metadata-only role.

        Read this before writing permissions for create-project-role,
        update-project-role or create-identity-privilege. Actions, condition keys
        and operators all differ per subject.
        """
        return describe_subjects(subject)

    @registry.tool(
        name="list-project-roles",
        toolset="core",
        min_mode="read-only",
        endpoints=(("GET", "/api/v1/projects/{projectId}/roles"),),
    )
    async def list_project_roles(projectId: str) -> dict[str, Any]:
        """List every role defined in a project, including its permission rules."""
        return await client.request("GET", f"/api/v1/projects/{projectId}/roles")

    @registry.tool(
        name="get-project-role",
        toolset="core",
        min_mode="read-only",
        endpoints=(("GET", "/api/v1/projects/{projectId}/roles/slug/{roleSlug}"),),
    )
    async def get_project_role(projectId: str, roleSlug: str) -> dict[str, Any]:
        """Get one project role by its slug, with its full permission list."""
        return await client.request(
            "GET", f"/api/v1/projects/{projectId}/roles/slug/{roleSlug}"
        )

    @registry.tool(
        name="create-project-role",
        toolset="core",
        min_mode="admin",
        endpoints=(("POST", "/api/v1/projects/{projectId}/roles"),),
    )
    async def create_project_role(
        projectId: str,
        slug: str,
        name: str,
        permissions: Annotated[list[dict[str, Any]], PERMISSIONS_FIELD],
        description: str | None = None,
    ) -> dict[str, Any]:
        """Create a custom project role with fine-grained permissions in Infisical.

        Defines a new named role inside one project: which resources (subjects) it
        covers, which actions it allows on each, and optional conditions narrowing a
        rule to matching resources — for example restricting `secrets` to
        `environment` prod and `secretPath` /app/**. Setting `inverted` on a rule
        turns it into a denial.

        Call describe-permission-subjects first. Valid actions, condition keys and
        operators differ per subject, and an invalid combination is rejected before
        the request goes out.
        """
        return await client.request(
            "POST",
            f"/api/v1/projects/{projectId}/roles",
            json={
                "slug": slug,
                "name": name,
                "description": description,
                "permissions": dump_permissions(permissions),
            },
        )

    @registry.tool(
        name="update-project-role",
        toolset="core",
        min_mode="admin",
        endpoints=(("PATCH", "/api/v1/projects/{projectId}/roles/{roleId}"),),
    )
    async def update_project_role(
        projectId: str,
        roleId: str,
        slug: str | None = None,
        name: str | None = None,
        description: str | None = None,
        permissions: Annotated[list[dict[str, Any]] | None, PERMISSIONS_FIELD] = None,
    ) -> dict[str, Any]:
        """Update an existing project role's permissions, name, slug or description.

        Modifies one custom role in place, identified by `roleId`.

        Supplying `permissions` REPLACES the role's entire permission list — it is
        not a merge. To add a single rule, call get-project-role first, append to the
        list it returns, and send the whole list back. Sending a partial list silently
        strips every rule you left out, revoking access from everyone holding the role.

        Omit `permissions` entirely to change only the name, slug or description.
        """
        body: dict[str, Any] = {"slug": slug, "name": name, "description": description}
        if permissions is not None:
            body["permissions"] = dump_permissions(permissions)
        return await client.request(
            "PATCH", f"/api/v1/projects/{projectId}/roles/{roleId}", json=body
        )

    @registry.tool(
        name="delete-project-role",
        toolset="core",
        min_mode="admin",
        endpoints=(("DELETE", "/api/v1/projects/{projectId}/roles/{roleId}"),),
    )
    async def delete_project_role(projectId: str, roleId: str) -> dict[str, Any]:
        """Delete a project role. Members holding only this role lose their access."""
        return await client.request(
            "DELETE", f"/api/v1/projects/{projectId}/roles/{roleId}"
        )
