"""Project memberships for users, machine identities and groups."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from ..registry import ToolRegistry

PrincipalType = Literal["user", "identity", "group"]

_LIST_PATHS: dict[str, str] = {
    "user": "/api/v1/projects/{projectId}/memberships",
    "identity": "/api/v1/projects/{projectId}/memberships/identities",
    "group": "/api/v1/projects/{projectId}/memberships/groups",
}

_MEMBER_PATHS: dict[str, str] = {
    "identity": "/api/v1/projects/{projectId}/memberships/identities/{memberId}",
    "group": "/api/v1/projects/{projectId}/memberships/groups/{memberId}",
}


class RoleAssignment(BaseModel):
    """One role grant, optionally time-boxed."""

    model_config = ConfigDict(extra="forbid")

    role: str = Field(description="Role slug, e.g. 'admin', 'viewer' or a custom slug.")
    isTemporary: bool | None = Field(
        default=None, description="True makes the grant expire."
    )
    temporaryMode: Literal["relative"] | None = Field(
        default=None, description="Required when isTemporary is true."
    )
    temporaryRange: str | None = Field(
        default=None, description="TTL such as '1h', '1d'. Required when isTemporary is true."
    )
    temporaryAccessStartTime: str | None = Field(
        default=None,
        description="ISO 8601 start time. Required when isTemporary is true.",
    )


def _dump_roles(roles: list[RoleAssignment] | list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    if not roles:
        return []
    return [r if isinstance(r, dict) else r.model_dump(exclude_none=True) for r in roles]


def register(registry: ToolRegistry) -> None:
    client = registry.client

    @registry.tool(
        name="list-project-members",
        toolset="core",
        min_mode="read-only",
        endpoints=(
            ("GET", "/api/v1/projects/{projectId}/memberships"),
            ("GET", "/api/v1/projects/{projectId}/memberships/identities"),
            ("GET", "/api/v1/projects/{projectId}/memberships/groups"),
        ),
    )
    async def list_project_members(
        projectId: str,
        type: Annotated[
            PrincipalType,
            Field(description="Which principal family to list: user, identity or group."),
        ] = "user",
    ) -> dict[str, Any]:
        """List a project's members. Choose the principal family with `type`:
        human users, machine identities, or groups."""
        return await client.request("GET", _LIST_PATHS[type].format(projectId=projectId))

    @registry.tool(
        name="add-project-member",
        toolset="core",
        min_mode="admin",
        endpoints=(
            ("POST", "/api/v1/projects/{projectId}/memberships"),
            ("POST", "/api/v1/projects/{projectId}/memberships/identities/{identityId}"),
            ("POST", "/api/v1/projects/{projectId}/memberships/groups/{groupId}"),
        ),
    )
    async def add_project_member(
        projectId: str,
        type: PrincipalType = "user",
        memberId: Annotated[
            str | None,
            Field(description="Identity or group id. Required when type is identity or group."),
        ] = None,
        emails: Annotated[
            list[str] | None, Field(description="User emails. Only for type=user.")
        ] = None,
        usernames: Annotated[
            list[str] | None, Field(description="Usernames. Only for type=user.")
        ] = None,
        roleSlugs: Annotated[
            list[str] | None,
            Field(description="Role slugs for type=user. Defaults to 'member' server-side."),
        ] = None,
        roles: Annotated[
            list[RoleAssignment] | None,
            Field(description="Role grants for type=identity or group; supports temporary access."),
        ] = None,
    ) -> dict[str, Any]:
        """Grant a user, machine identity or group access to a project.

        For type=user supply emails or usernames plus roleSlugs. For
        type=identity or type=group supply memberId plus roles.
        """
        if type == "user":
            if not emails and not usernames:
                raise ValueError("type=user requires emails or usernames")
            return await client.request(
                "POST",
                f"/api/v1/projects/{projectId}/memberships",
                json={"emails": emails, "usernames": usernames, "roleSlugs": roleSlugs},
            )
        if not memberId:
            raise ValueError(f"type={type} requires memberId")
        return await client.request(
            "POST",
            _MEMBER_PATHS[type].format(projectId=projectId, memberId=memberId),
            json={"roles": _dump_roles(roles) or None},
        )

    @registry.tool(
        name="update-project-member-roles",
        toolset="core",
        min_mode="admin",
        endpoints=(
            ("PATCH", "/api/v1/projects/{projectId}/memberships/{membershipId}"),
            ("PATCH", "/api/v1/projects/{projectId}/memberships/identities/{identityId}"),
            ("PATCH", "/api/v1/projects/{projectId}/memberships/groups/{groupId}"),
        ),
    )
    async def update_project_member_roles(
        projectId: str,
        memberId: Annotated[
            str,
            Field(
                description=(
                    "For type=user this is the membership id from list-project-members; "
                    "for identity or group it is the identity or group id."
                )
            ),
        ],
        roles: Annotated[
            list[RoleAssignment],
            Field(description="The complete replacement role list. Not a merge."),
        ],
        type: PrincipalType = "user",
    ) -> dict[str, Any]:
        """Replace a member's roles. The list you send becomes the member's full
        role set, so include every role they should keep."""
        path = (
            f"/api/v1/projects/{projectId}/memberships/{memberId}"
            if type == "user"
            else _MEMBER_PATHS[type].format(projectId=projectId, memberId=memberId)
        )
        return await client.request("PATCH", path, json={"roles": _dump_roles(roles)})

    @registry.tool(
        name="remove-project-member",
        toolset="core",
        min_mode="admin",
        endpoints=(
            ("DELETE", "/api/v1/projects/{projectId}/memberships"),
            ("DELETE", "/api/v1/projects/{projectId}/memberships/identities/{identityId}"),
            ("DELETE", "/api/v1/projects/{projectId}/memberships/groups/{groupId}"),
        ),
    )
    async def remove_project_member(
        projectId: str,
        type: PrincipalType = "user",
        memberId: Annotated[
            str | None, Field(description="Identity or group id. Required unless type=user.")
        ] = None,
        emails: Annotated[
            list[str] | None, Field(description="User emails. Only for type=user.")
        ] = None,
        usernames: Annotated[
            list[str] | None, Field(description="Usernames. Only for type=user.")
        ] = None,
    ) -> dict[str, Any]:
        """Revoke a user, machine identity or group's access to a project."""
        if type == "user":
            if not emails and not usernames:
                raise ValueError("type=user requires emails or usernames")
            return await client.request(
                "DELETE",
                f"/api/v1/projects/{projectId}/memberships",
                json={"emails": emails, "usernames": usernames},
            )
        if not memberId:
            raise ValueError(f"type={type} requires memberId")
        return await client.request(
            "DELETE", _MEMBER_PATHS[type].format(projectId=projectId, memberId=memberId)
        )

    @registry.tool(
        name="invite-members-to-project",
        toolset="core",
        min_mode="admin",
        endpoints=(("POST", "/api/v1/projects/{projectId}/memberships"),),
    )
    async def invite_members_to_project(
        projectId: str,
        emails: list[str] | None = None,
        usernames: list[str] | None = None,
        roleSlugs: list[str] | None = None,
    ) -> dict[str, Any]:
        """Invite users to a project by email or username.

        Kept for compatibility with the official Infisical MCP server;
        add-project-member covers this and machine identities and groups too.
        """
        if not emails and not usernames:
            raise ValueError("Provide emails or usernames")
        return await client.request(
            "POST",
            f"/api/v1/projects/{projectId}/memberships",
            json={"emails": emails, "usernames": usernames, "roleSlugs": roleSlugs},
        )
