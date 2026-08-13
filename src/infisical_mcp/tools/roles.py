"""Project roles: the permission catalog and role CRUD."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field

from ..permissions import (
    PERMISSIONS_ARG_DESCRIPTION,
    describe_subjects,
    validate_permissions,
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
        """List every permission subject with its valid actions, condition keys and
        operators, and whether it supports inverted (deny) rules.

        Read this before writing permissions for create-project-role or
        update-project-role. Actions and condition keys differ per subject.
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
        """Create a project role with fine-grained permissions.

        Conditions narrow a rule to matching resources, for example restricting
        'secrets' to environment prod and secretPath /app/**. Setting inverted
        to true turns a rule into a denial.
        """
        return await client.request(
            "POST",
            f"/api/v1/projects/{projectId}/roles",
            json={
                "slug": slug,
                "name": name,
                "description": description,
                "permissions": validate_permissions(
                    [p if isinstance(p, dict) else p.model_dump(exclude_none=True) for p in permissions]
                ),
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
        """Update a project role.

        Supplying permissions REPLACES the role's entire permission list — it is
        not a merge. To add one rule, call get-project-role first, append to the
        list you get back, and send the whole list. Omit permissions entirely to
        change only the name, slug or description.
        """
        body: dict[str, Any] = {"slug": slug, "name": name, "description": description}
        if permissions is not None:
            body["permissions"] = validate_permissions(
                [p if isinstance(p, dict) else p.model_dump(exclude_none=True) for p in permissions]
            )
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
