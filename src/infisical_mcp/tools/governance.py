"""Audit logs and project templates."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import Field

from ..permissions import validate_permissions
from ..registry import ToolRegistry

TEMPLATES = "/api/v1/project-templates"


def _validate_template_roles(roles: list[dict[str, Any]] | None) -> list[dict[str, Any]] | None:
    """Validate a template's role permissions the way project roles are validated.

    A template's roles carry the same permission shape as a project role, so an
    invalid rule should be rejected here too rather than forwarded. Without this the
    same malformed entry is caught pre-flight by create-project-role and silently
    accepted by create-project-template.
    """
    if roles is None:
        return None
    validated = []
    for role in roles:
        entry = dict(role)
        if "permissions" in entry:
            entry["permissions"] = validate_permissions(entry["permissions"])
        validated.append(entry)
    return validated


def register(registry: ToolRegistry) -> None:
    client = registry.client

    @registry.tool(
        name="get-audit-logs",
        toolset="governance",
        min_mode="read-only",
        endpoints=(("GET", "/api/v1/organization/audit-logs"),),
    )
    async def get_audit_logs(
        projectId: str | None = None,
        environment: str | None = None,
        eventType: Annotated[
            str | None, Field(description="Event name, e.g. 'create-secret'.")
        ] = None,
        actor: Annotated[str | None, Field(description="Actor id to filter by.")] = None,
        actorType: Annotated[
            str | None, Field(description="'user', 'identity' or 'serviceTokenV3'.")
        ] = None,
        secretPath: str | None = None,
        secretKey: str | None = None,
        startDate: Annotated[str | None, Field(description="ISO 8601 timestamp.")] = None,
        endDate: Annotated[str | None, Field(description="ISO 8601 timestamp.")] = None,
        limit: Annotated[
            int, Field(ge=1, le=100, description="Page size, 1-100. Keep small; log entries are verbose.")
        ] = 20,
        offset: int = 0,
    ) -> dict[str, Any]:
        """Query the organization's audit log.

        Narrow with projectId, eventType and a date range — an unfiltered query
        returns a lot of noise.
        """
        return await client.request(
            "GET",
            "/api/v1/organization/audit-logs",
            params={
                "projectId": projectId,
                "environment": environment,
                "eventType": eventType,
                "actor": actor,
                "actorType": actorType,
                "secretPath": secretPath,
                "secretKey": secretKey,
                "startDate": startDate,
                "endDate": endDate,
                "limit": limit,
                "offset": offset,
            },
        )

    @registry.tool(
        name="list-project-templates",
        toolset="governance",
        min_mode="read-only",
        endpoints=(("GET", TEMPLATES),),
    )
    async def list_project_templates() -> dict[str, Any]:
        """List the project templates defined in the organization."""
        return await client.request("GET", TEMPLATES)

    @registry.tool(
        name="get-project-template",
        toolset="governance",
        min_mode="read-only",
        endpoints=(("GET", f"{TEMPLATES}/{{templateId}}"),),
    )
    async def get_project_template(templateId: str) -> dict[str, Any]:
        """Get one project template with its roles and environments."""
        return await client.request("GET", f"{TEMPLATES}/{templateId}")

    @registry.tool(
        name="create-project-template",
        toolset="governance",
        min_mode="admin",
        endpoints=(("POST", TEMPLATES),),
    )
    async def create_project_template(
        name: str,
        type: Annotated[
            Literal["secret-manager", "cert-manager", "kms", "ssh"],
            Field(description="Which project type this template applies to."),
        ],
        description: str | None = None,
        roles: Annotated[
            list[dict[str, Any]] | None,
            Field(description="Role definitions, same permission shape as project roles."),
        ] = None,
        environments: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Create a project template so new projects start with the same roles
        and environments."""
        return await client.request(
            "POST",
            TEMPLATES,
            json={
                "name": name,
                "type": type,
                "description": description,
                "roles": _validate_template_roles(roles),
                "environments": environments,
            },
        )

    @registry.tool(
        name="update-project-template",
        toolset="governance",
        min_mode="admin",
        endpoints=(("PATCH", f"{TEMPLATES}/{{templateId}}"),),
    )
    async def update_project_template(
        templateId: str,
        name: str | None = None,
        description: str | None = None,
        roles: list[dict[str, Any]] | None = None,
        environments: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Update a project template. Supplying roles or environments replaces
        that list wholesale."""
        return await client.request(
            "PATCH",
            f"{TEMPLATES}/{templateId}",
            json={
                "name": name,
                "description": description,
                "roles": _validate_template_roles(roles),
                "environments": environments,
            },
        )

    @registry.tool(
        name="delete-project-template",
        toolset="governance",
        min_mode="admin",
        endpoints=(("DELETE", f"{TEMPLATES}/{{templateId}}"),),
    )
    async def delete_project_template(templateId: str) -> dict[str, Any]:
        """Delete a project template. Existing projects are unaffected."""
        return await client.request("DELETE", f"{TEMPLATES}/{templateId}")
