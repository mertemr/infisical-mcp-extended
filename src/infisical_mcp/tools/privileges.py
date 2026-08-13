"""Additional privileges granted to a machine identity within one project."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field

from ..permissions import PERMISSIONS_ARG_DESCRIPTION, validate_permissions
from ..registry import ToolRegistry

BASE = "/api/v2/identity-project-additional-privilege"


def _build_type(
    is_temporary: bool,
    temporary_range: str | None,
    temporary_access_start_time: str | None,
) -> dict[str, Any]:
    if not is_temporary:
        return {"isTemporary": False}
    if not temporary_range:
        raise ValueError("isTemporary=true requires temporaryRange, e.g. '1h' or '1d'")
    if not temporary_access_start_time:
        raise ValueError(
            "isTemporary=true requires temporaryAccessStartTime as an ISO 8601 timestamp"
        )
    return {
        "isTemporary": True,
        "temporaryMode": "relative",
        "temporaryRange": temporary_range,
        "temporaryAccessStartTime": temporary_access_start_time,
    }


def _dump(permissions: list[Any]) -> list[dict[str, Any]]:
    return validate_permissions(
        [p if isinstance(p, dict) else p.model_dump(exclude_none=True) for p in permissions]
    )


def register(registry: ToolRegistry) -> None:
    client = registry.client

    @registry.tool(
        name="list-identity-privileges",
        toolset="core",
        min_mode="read-only",
        endpoints=(("GET", BASE),),
    )
    async def list_identity_privileges(projectId: str, identityId: str) -> dict[str, Any]:
        """List the extra permissions a machine identity holds in a project,
        beyond whatever its assigned roles grant."""
        return await client.request(
            "GET", BASE, params={"projectId": projectId, "identityId": identityId}
        )

    @registry.tool(
        name="create-identity-privilege",
        toolset="core",
        min_mode="admin",
        endpoints=(("POST", BASE),),
    )
    async def create_identity_privilege(
        projectId: str,
        identityId: str,
        permissions: Annotated[list[dict[str, Any]], Field(description=PERMISSIONS_ARG_DESCRIPTION)],
        slug: str | None = None,
        isTemporary: Annotated[
            bool, Field(description="True grants time-boxed access that expires.")
        ] = False,
        temporaryRange: Annotated[
            str | None, Field(description="TTL such as '1h' or '1d'. Required when isTemporary.")
        ] = None,
        temporaryAccessStartTime: Annotated[
            str | None,
            Field(description="ISO 8601 start time. Required when isTemporary."),
        ] = None,
    ) -> dict[str, Any]:
        """Grant a machine identity extra permissions in a project, permanently or
        for a bounded window.

        Use this for break-glass access instead of widening a shared role.
        Call describe-permission-subjects for the valid subjects and actions.
        """
        return await client.request(
            "POST",
            BASE,
            json={
                "projectId": projectId,
                "identityId": identityId,
                "slug": slug,
                "permissions": _dump(permissions),
                "type": _build_type(isTemporary, temporaryRange, temporaryAccessStartTime),
            },
        )

    @registry.tool(
        name="update-identity-privilege",
        toolset="core",
        min_mode="admin",
        endpoints=(("PATCH", f"{BASE}/{{id}}"),),
    )
    async def update_identity_privilege(
        id: str,
        slug: str,
        permissions: Annotated[list[dict[str, Any]], Field(description=PERMISSIONS_ARG_DESCRIPTION)],
        isTemporary: Annotated[
            bool,
            Field(
                description=(
                    "True grants time-boxed access that expires. No default: "
                    "an existing temporary window is not preserved unless "
                    "restated here, so guessing False would silently make it "
                    "permanent."
                )
            ),
        ],
        temporaryRange: Annotated[
            str | None, Field(description="TTL such as '1h' or '1d'. Required when isTemporary.")
        ] = None,
        temporaryAccessStartTime: Annotated[
            str | None,
            Field(description="ISO 8601 start time. Required when isTemporary."),
        ] = None,
    ) -> dict[str, Any]:
        """Update an identity's additional privilege.

        Infisical's API requires the full privilege on every update. Read it
        first with list-identity-privileges, then resend slug, the merged
        permission list, and the access window (isTemporary and, if true,
        temporaryRange/temporaryAccessStartTime) so a rename cannot silently
        drop an existing time-boxed grant.
        """
        return await client.request(
            "PATCH",
            f"{BASE}/{id}",
            json={
                "slug": slug,
                "permissions": _dump(permissions),
                "type": _build_type(isTemporary, temporaryRange, temporaryAccessStartTime),
            },
        )

    @registry.tool(
        name="delete-identity-privilege",
        toolset="core",
        min_mode="admin",
        endpoints=(("DELETE", f"{BASE}/{{id}}"),),
    )
    async def delete_identity_privilege(id: str) -> dict[str, Any]:
        """Revoke an identity's additional privilege."""
        return await client.request("DELETE", f"{BASE}/{id}")
