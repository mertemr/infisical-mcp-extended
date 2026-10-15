"""Organization roles, organization memberships and groups."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field

from ..permissions import describe_org_subjects, dump_org_permissions
from ..registry import ToolRegistry
from .members import RoleAssignment, _dump_roles

ROLES = "/api/v1/organization/roles"
MEMBERSHIPS = "/api/v2/organizations/{organizationId}/memberships"
GROUPS = "/api/v1/groups"
GROUP_MEMBERSHIPS = "/api/v1/organizations/memberships/groups"

PERMISSIONS_FIELD = Field(
    description=(
        "Organization permission rules, as a list of objects. Each entry needs a 'subject', "
        "an 'action' (one action or a list of them), and optionally 'conditions' and 'inverted'. "
        "Org subjects and actions differ from project ones - call describe-org-permission-subjects "
        "first. Invalid combinations are rejected before any request is sent."
    )
)


def register(registry: ToolRegistry) -> None:
    client = registry.client

    @registry.tool(name="describe-org-permission-subjects", toolset="org", min_mode="read-only")
    async def describe_org_permission_subjects(
        subject: Annotated[str | None, Field(description="Limit the answer to one subject, e.g. 'member'.")] = None,
    ) -> dict[str, Any]:
        """List the permission subjects, actions, condition keys and operators
        available for Infisical organization roles.

        Org roles govern organization-wide resources such as members, groups,
        machine identities, roles and SSO. Access to secrets is granted by project
        roles (describe-permission-subjects), but some org actions reach secrets
        indirectly, e.g. organization-admin-console access-all-projects and
        secrets-management-insights search-all-secret-values.

        Read this before writing permissions for create-org-role or update-org-role.
        """
        return describe_org_subjects(subject)

    @registry.tool(name="list-org-roles", toolset="org", min_mode="read-only", endpoints=(("GET", ROLES),))
    async def list_org_roles() -> dict[str, Any]:
        """List the organization's roles. Permissions are not included; use get-org-role for a role's rules."""
        return await client.request("GET", ROLES)

    @registry.tool(
        name="get-org-role",
        toolset="org",
        min_mode="read-only",
        endpoints=(("GET", f"{ROLES}/{{roleId}}"),),
    )
    async def get_org_role(roleId: str) -> dict[str, Any]:
        """Get one organization role by id, with its full permission list."""
        return await client.request("GET", f"{ROLES}/{roleId}")

    @registry.tool(
        name="get-org-role-by-slug",
        toolset="org",
        min_mode="read-only",
        endpoints=(("GET", f"{ROLES}/slug/{{roleSlug}}"),),
    )
    async def get_org_role_by_slug(roleSlug: str) -> dict[str, Any]:
        """Get one organization role by slug, with its full permission list."""
        return await client.request("GET", f"{ROLES}/slug/{roleSlug}")

    @registry.tool(name="create-org-role", toolset="org", min_mode="admin", endpoints=(("POST", ROLES),))
    async def create_org_role(
        slug: str,
        name: str,
        permissions: Annotated[list[dict[str, Any]], PERMISSIONS_FIELD],
        description: str | None = None,
    ) -> dict[str, Any]:
        """Create a custom organization role.

        Call describe-org-permission-subjects first. Valid actions differ per
        subject and from project roles, and an invalid combination is rejected
        before the request goes out.
        """
        return await client.request(
            "POST",
            ROLES,
            json={
                "slug": slug,
                "name": name,
                "description": description,
                "permissions": dump_org_permissions(permissions),
            },
        )

    @registry.tool(
        name="update-org-role",
        toolset="org",
        min_mode="admin",
        endpoints=(("PATCH", f"{ROLES}/{{roleId}}"),),
    )
    async def update_org_role(
        roleId: str,
        slug: str | None = None,
        name: str | None = None,
        description: str | None = None,
        permissions: Annotated[list[dict[str, Any]] | None, PERMISSIONS_FIELD] = None,
    ) -> dict[str, Any]:
        """Update an organization role's permissions, name, slug or description.

        Supplying `permissions` REPLACES the role's entire permission list - it is
        not a merge. To add a single rule, call get-org-role first, append to the
        list it returns, and send the whole list back. Sending a partial list silently
        strips every rule you left out, revoking access from everyone holding the role.

        Omit `permissions` entirely to change only the name, slug or description.
        """
        body: dict[str, Any] = {"slug": slug, "name": name, "description": description}
        if permissions is not None:
            body["permissions"] = dump_org_permissions(permissions)
        return await client.request("PATCH", f"{ROLES}/{roleId}", json=body)

    @registry.tool(
        name="delete-org-role",
        toolset="org",
        min_mode="admin",
        endpoints=(("DELETE", f"{ROLES}/{{roleId}}"),),
    )
    async def delete_org_role(roleId: str) -> dict[str, Any]:
        """Delete a custom organization role.

        Reassign whoever holds it first: check list-org-members,
        list-org-identity-memberships and list-org-group-memberships.
        """
        return await client.request("DELETE", f"{ROLES}/{roleId}")

    @registry.tool(
        name="list-org-members",
        toolset="org",
        min_mode="read-only",
        endpoints=(("GET", MEMBERSHIPS),),
    )
    async def list_org_members(organizationId: str) -> dict[str, Any]:
        """List the organization's users with their org role and active state.

        organizationId is the orgId field on any project from list-projects, or on
        any role from list-org-roles or group from list-groups. Each entry's `id` is
        the membershipId that update-org-member and remove-org-member take; roleId
        points at a custom role when one is assigned.
        """
        return await client.request("GET", MEMBERSHIPS.format(organizationId=organizationId))

    @registry.tool(
        name="update-org-member",
        toolset="org",
        min_mode="admin",
        endpoints=(("PATCH", f"{MEMBERSHIPS}/{{membershipId}}"),),
    )
    async def update_org_member(
        organizationId: str,
        membershipId: Annotated[str, Field(description="The membership's id from list-org-members, not the user id.")],
        role: Annotated[
            str | None,
            Field(description="Org role slug: 'admin', 'member', 'no-access' or a custom role's slug."),
        ] = None,
        isActive: Annotated[
            bool | None,
            Field(description="False suspends the user's access to the organization; true restores it."),
        ] = None,
    ) -> dict[str, Any]:
        """Change a user's organization role, or suspend or restore their access.

        Get organizationId and membershipId from list-org-members. Suspending with
        isActive=false is the reversible alternative to remove-org-member.
        """
        return await client.request(
            "PATCH",
            f"{MEMBERSHIPS.format(organizationId=organizationId)}/{membershipId}",
            json={"role": role, "isActive": isActive},
        )

    @registry.tool(
        name="remove-org-member",
        toolset="org",
        min_mode="admin",
        endpoints=(("DELETE", f"{MEMBERSHIPS}/{{membershipId}}"),),
    )
    async def remove_org_member(
        organizationId: str,
        membershipId: Annotated[str, Field(description="The membership's id from list-org-members, not the user id.")],
    ) -> dict[str, Any]:
        """Remove a user from the organization, revoking their access to it and its projects.

        Irreversible: the user has to be invited again and every project role
        re-granted. Use update-org-member with isActive=false to suspend instead.
        """
        return await client.request("DELETE", f"{MEMBERSHIPS.format(organizationId=organizationId)}/{membershipId}")

    @registry.tool(
        name="list-org-identity-memberships",
        toolset="org",
        min_mode="read-only",
        endpoints=(("GET", "/api/v2/organizations/{orgId}/identity-memberships"),),
    )
    async def list_org_identity_memberships(
        organizationId: str,
        offset: int | None = None,
        limit: int | None = None,
    ) -> dict[str, Any]:
        """List the organization's machine identities with their org role and auth methods.

        organizationId is the orgId field on any project from list-projects. Returns 100 per
        page by default; totalCount says how many exist, page with offset.
        """
        return await client.request(
            "GET",
            f"/api/v2/organizations/{organizationId}/identity-memberships",
            params={"offset": offset, "limit": limit},
        )

    @registry.tool(name="list-groups", toolset="org", min_mode="read-only", endpoints=(("GET", GROUPS),))
    async def list_groups() -> dict[str, Any]:
        """List the organization's user groups with their org role."""
        return {"groups": await client.request("GET", GROUPS)}

    @registry.tool(name="get-group", toolset="org", min_mode="read-only", endpoints=(("GET", f"{GROUPS}/{{id}}"),))
    async def get_group(groupId: str) -> dict[str, Any]:
        """Get one group by id, with its org role."""
        return await client.request("GET", f"{GROUPS}/{groupId}")

    @registry.tool(name="create-group", toolset="org", min_mode="admin", endpoints=(("POST", GROUPS),))
    async def create_group(
        name: str,
        slug: str | None = None,
        role: Annotated[
            str | None,
            Field(description="Org role slug for the group. Infisical defaults it to 'no-access'."),
        ] = None,
    ) -> dict[str, Any]:
        """Create a user group in the organization.

        Grant it project access afterwards with add-project-member type=group.
        """
        return await client.request("POST", GROUPS, json={"name": name, "slug": slug, "role": role})

    @registry.tool(name="update-group", toolset="org", min_mode="admin", endpoints=(("PATCH", f"{GROUPS}/{{id}}"),))
    async def update_group(
        groupId: str,
        name: str | None = None,
        slug: str | None = None,
        role: Annotated[str | None, Field(description="Org role slug for the group.")] = None,
    ) -> dict[str, Any]:
        """Rename a group or change its org role. Only supplied fields change.

        A new role applies at once to every user and machine identity in the group.
        """
        return await client.request("PATCH", f"{GROUPS}/{groupId}", json={"name": name, "slug": slug, "role": role})

    @registry.tool(name="delete-group", toolset="org", min_mode="admin", endpoints=(("DELETE", f"{GROUPS}/{{id}}"),))
    async def delete_group(groupId: str) -> dict[str, Any]:
        """Delete a group. Its members lose every org and project access granted through it."""
        return await client.request("DELETE", f"{GROUPS}/{groupId}")

    @registry.tool(
        name="list-group-members",
        toolset="org",
        min_mode="read-only",
        endpoints=(("GET", f"{GROUPS}/{{id}}/members"),),
    )
    async def list_group_members(groupId: str, offset: int | None = None, limit: int | None = None) -> dict[str, Any]:
        """List a group's members, both users and machine identities.

        Returns only 10 per page by default; pass limit (max 100) and page with
        offset until totalCount is reached.
        """
        return await client.request("GET", f"{GROUPS}/{groupId}/members", params={"offset": offset, "limit": limit})

    @registry.tool(
        name="add-group-user",
        toolset="org",
        min_mode="admin",
        endpoints=(("POST", f"{GROUPS}/{{id}}/users/{{username}}"),),
    )
    async def add_group_user(groupId: str, username: str) -> dict[str, Any]:
        """Add a user to a group. They inherit every org and project role the group holds at once."""
        return await client.request("POST", f"{GROUPS}/{groupId}/users/{username}")

    @registry.tool(
        name="remove-group-user",
        toolset="org",
        min_mode="admin",
        endpoints=(("DELETE", f"{GROUPS}/{{id}}/users/{{username}}"),),
    )
    async def remove_group_user(groupId: str, username: str) -> dict[str, Any]:
        """Remove a user from a group, revoking the access the group gave them."""
        return await client.request("DELETE", f"{GROUPS}/{groupId}/users/{username}")

    @registry.tool(
        name="add-group-identity",
        toolset="org",
        min_mode="admin",
        endpoints=(("POST", f"{GROUPS}/{{id}}/machine-identities/{{machineIdentityId}}"),),
    )
    async def add_group_identity(groupId: str, identityId: str) -> dict[str, Any]:
        """Add a machine identity to a group. It inherits every org and project role the group holds at once."""
        return await client.request("POST", f"{GROUPS}/{groupId}/machine-identities/{identityId}")

    @registry.tool(
        name="remove-group-identity",
        toolset="org",
        min_mode="admin",
        endpoints=(("DELETE", f"{GROUPS}/{{id}}/machine-identities/{{machineIdentityId}}"),),
    )
    async def remove_group_identity(groupId: str, identityId: str) -> dict[str, Any]:
        """Remove a machine identity from a group, revoking the access the group gave it."""
        return await client.request("DELETE", f"{GROUPS}/{groupId}/machine-identities/{identityId}")

    @registry.tool(
        name="list-group-projects",
        toolset="org",
        min_mode="read-only",
        endpoints=(("GET", f"{GROUPS}/{{id}}/projects"),),
    )
    async def list_group_projects(groupId: str, offset: int | None = None, limit: int | None = None) -> dict[str, Any]:
        """List the projects a group has been added to.

        Returns only 10 per page by default; pass limit (max 100) and page with
        offset until totalCount is reached. The group's role in each project is on
        list-project-members type=group.
        """
        return await client.request(
            "GET",
            f"{GROUPS}/{groupId}/projects",
            # Without the filter Infisical lists every project in the organization.
            params={"filter": "assignedProjects", "offset": offset, "limit": limit},
        )

    @registry.tool(
        name="list-org-group-memberships",
        toolset="org",
        min_mode="read-only",
        endpoints=(("GET", GROUP_MEMBERSHIPS),),
    )
    async def list_org_group_memberships(offset: int | None = None, limit: int | None = None) -> dict[str, Any]:
        """List the groups in the organization with their org roles, including time-boxed ones."""
        return await client.request("GET", GROUP_MEMBERSHIPS, params={"offset": offset, "limit": limit})

    @registry.tool(
        name="update-org-group-membership-roles",
        toolset="org",
        min_mode="admin",
        endpoints=(("PATCH", f"{GROUP_MEMBERSHIPS}/{{groupId}}"),),
    )
    async def update_org_group_membership_roles(
        groupId: str,
        roles: Annotated[
            list[RoleAssignment],
            Field(description="The complete replacement org role list. Not a merge."),
        ],
    ) -> dict[str, Any]:
        """Replace a group's organization roles. The list you send becomes the
        group's full org role set, so include every role it should keep."""
        return await client.request("PATCH", f"{GROUP_MEMBERSHIPS}/{groupId}", json={"roles": _dump_roles(roles)})
