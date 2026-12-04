"""Read-only access reports: who can reach what in a project or the organization."""

from __future__ import annotations

import asyncio
import re
from collections.abc import Awaitable
from datetime import UTC, datetime
from typing import Annotated, Any

from pydantic import Field

from ..client import InfisicalClient, InfisicalError
from ..registry import ToolRegistry

PRIVILEGES = "/api/v2/identity-project-additional-privilege"

SECRET_ACTIONS = ("describeSecret", "readValue", "create", "edit", "delete")
PREDEFINED_PROJECT_ROLES = frozenset({"admin", "member", "viewer", "no-access"})
PREDEFINED_ORG_ROLES = frozenset({"admin", "member", "no-access"})

PROJECT_BLIND_SPOTS = (
    "User additional privileges: the published API has no endpoint to list them, so a user may hold more "
    "than their roles show.",
    "Approval policies for secret changes and access requests: not in the published API spec.",
    "Organization admins can grant themselves access to this project; run audit-org-access to list them.",
    "Legacy service tokens: the published API has no endpoint to list a project's tokens.",
    "Only the secrets subject is evaluated; dynamic secrets, imports, syncs and rotations carry their own rules.",
    "The order Infisical applies two roles' or two privileges' rules in; a cell that depends on it says verify.",
)
ORG_BLIND_SPOTS = (
    "Project access is granted per project; run audit-project-access for each one.",
    "Organization admins can grant themselves access to any project, whatever their project roles say.",
)

# How little a rule match pins down, from a plain match to one this report cannot evaluate.
_MATCH_RANK = {"all": 0, "scoped": 1, "conditional": 2, "unknown": 3}
_UNSUPPORTED_GLOB = re.compile(r"[\[\]{}()!+@\\]")
_GLOB_TOKENS = re.compile(r"(/\*\*(?=/|$)|\*\*|\*|\?)")
_GLOB_REGEX = {"/**": "(?:/.*)?", "**": ".*", "*": "[^/]*", "?": "[^/]"}


def _as_list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else [value]


def glob_to_regex(pattern: str) -> re.Pattern[str] | None:
    """Translate the common picomatch cases: '**' spans '/', '*' and '?' stay within one segment, and
    '/**' also matches the bare parent. None for classes, braces, extglobs or escapes."""
    if _UNSUPPORTED_GLOB.search(pattern):
        return None
    return re.compile("".join(_GLOB_REGEX.get(token, re.escape(token)) for token in _GLOB_TOKENS.split(pattern)))


def eval_condition(value: str, condition: Any) -> tuple[bool | None, bool]:
    """Evaluate one condition against a concrete value, returning (matched, approximate).

    A bare value means $eq, and every operator in an operator object must hold. matched is None
    when an operator or glob cannot be evaluated here; approximate is True whenever $glob was used.
    """
    operators = condition if isinstance(condition, dict) else {"$eq": condition}
    matched: bool | None = True
    approximate = False
    for operator, operand in operators.items():
        if operator == "$eq":
            result: bool | None = value == operand
        elif operator == "$ne":
            result = value != operand
        elif operator == "$in" and isinstance(operand, list):
            result = value in operand
        elif operator == "$glob" and isinstance(operand, str):
            approximate = True
            regex = glob_to_regex(operand)
            result = None if regex is None else regex.fullmatch(value) is not None
        else:
            result = None
        if result is False:
            return False, approximate
        if result is None:
            matched = None
    return matched, approximate


def secret_actions(rule: dict[str, Any]) -> set[str]:
    """The secrets action names a rule applies to, the legacy 'read' kept as a name of its own."""
    return set(_as_list(rule.get("action"))) if "secrets" in _as_list(rule.get("subject")) else set()


def match_rule(rule: dict[str, Any], environment: str, path: str | None = None) -> tuple[str, bool]:
    """How a secrets rule applies to an environment, or to one folder path in it: (match, approximate).

    match is "none", "all", "scoped" (limited by secretPath while no path is given), "conditional"
    (depends on per-secret attributes such as secretName or secretTags) or "unknown".
    """
    if "unavailable" in rule:
        return "unknown", False
    conditions = rule.get("conditions") or {}
    if not isinstance(conditions, dict):
        return "unknown", False
    outcome, approximate = "all", False
    for key, condition in conditions.items():
        if key == "environment" or (key == "secretPath" and path is not None):
            matched, approx = eval_condition(environment if key == "environment" else path, condition)
            approximate = approximate or approx
            result = {True: "all", False: "none", None: "unknown"}[matched]
        else:
            result = "scoped" if key == "secretPath" else "conditional"
        if result == "none":
            return "none", approximate
        outcome = max(outcome, result, key=_MATCH_RANK.__getitem__)
    return outcome, approximate


def _scope(rule: dict[str, Any]) -> dict[str, Any]:
    conditions = rule.get("conditions") if isinstance(rule.get("conditions"), dict) else {}
    return {"source": rule["source"], **{key: value for key, value in conditions.items() if key != "environment"}}


def evaluate_cell(
    rules: list[dict[str, Any]], action: str, environment: str, path: str | None = None
) -> dict[str, Any] | None:
    """Whether a principal's secrets rules grant one action in an environment, or in one folder of it.

    Rules apply in order and the last match wins, as in Infisical's CASL check. None means no
    access: no allow matches, or the last unconditional match is a deny. Otherwise "access" is
    "full", "partial" (narrowed by allowWhere / denyWhere, quoted verbatim), "conditional" (depends
    on per-secret attributes) or "verify" (cannot be decided from the rules; see "reason"), which
    includes an unconditional match that overrides another role's or privilege's rules, since
    Infisical fixes no order between those, or that matched only through an approximate $glob.

    Infisical grants describeSecret and readValue when either that action or the legacy 'read'
    passes, each checked against its own rules, so a deny on one name never cancels an allow on the other.
    """
    if action not in ("describeSecret", "readValue"):
        return _evaluate(rules, {action}, environment, path)
    current, legacy = (_evaluate(rules, {name}, environment, path) for name in (action, "read"))
    if current is None or legacy is None:
        return current or legacy
    if "full" in (current["access"], legacy["access"]):
        return current if current["access"] == "full" else legacy
    if "denyWhere" not in current and "denyWhere" not in legacy:
        return _evaluate(rules, {action, "read"}, environment, path)
    return {
        "via": sorted({*current["via"], *legacy["via"]}),
        "access": "verify",
        "reason": f"granted if either the {action} or the legacy read rules allow it, and neither does outright",
        "byAction": {action: current, "read": legacy},
    }


def _unordered(source: str, other: str) -> bool:
    """Infisical applies privileges after roles, but fixes no order between two roles or two privileges."""
    return source != other and source.startswith("role:") == other.startswith("role:")


def _evaluate(
    rules: list[dict[str, Any]], actions: set[str], environment: str, path: str | None
) -> dict[str, Any] | None:
    matching: list[tuple[str, bool, dict[str, Any]]] = []
    approximate = False
    for rule in rules:
        if not actions & secret_actions(rule):
            continue
        match, approx = match_rule(rule, environment, path)
        approximate = approximate or approx
        if match != "none":
            matching.append((match, approx, rule))
    # The last matching rule decides, so an unconditional match overrides every rule before it.
    last = max((i for i, (match, _, _) in enumerate(matching) if match == "all"), default=None)
    if last is not None:
        _, approx, decisive = matching[last]
        overridden = [
            rule
            for _, _, rule in matching[:last]
            if "unavailable" in rule or bool(rule.get("inverted")) != bool(decisive.get("inverted"))
        ]
        unordered = sorted({rule["source"] for rule in overridden if _unordered(rule["source"], decisive["source"])})
        if overridden and (approx or unordered):
            reason = (
                f"{decisive['source']} overrides the rules before it only through an approximate $glob match: "
                f"{decisive.get('conditions')}"
                if approx
                else f"{decisive['source']} overrides {', '.join(unordered)} only if Infisical applies it last, "
                "and Infisical fixes no order between roles or between privileges"
            )
            verify: dict[str, Any] = {
                "via": sorted({rule["source"] for rule in [*overridden, decisive] if not rule.get("inverted")}),
                "access": "verify",
                "reason": reason,
            }
            if approximate:
                verify["approximate"] = True
            return verify
        matching = matching[last + 1 :] if decisive.get("inverted") else matching[last:]
    allows = [(match, rule) for match, _, rule in matching if not rule.get("inverted")]
    denies = [(match, rule) for match, _, rule in matching if rule.get("inverted")]
    if not allows:
        return None

    cell: dict[str, Any] = {"via": sorted({rule["source"] for _, rule in allows})}
    unknown = [rule for match, rule in allows + denies if match == "unknown"]
    full_allow = any(match == "all" for match, _ in allows)
    if unknown:
        cell["access"] = "verify"
        cell["reason"] = "; ".join(
            rule.get("unavailable") or f"{rule['source']}: cannot evaluate {rule.get('conditions')}" for rule in unknown
        )
    elif full_allow:
        cell["access"] = "partial" if denies else "full"
    elif denies:
        cell["access"] = "verify"
        cell["reason"] = "allow and deny rules both apply only partially"
    else:
        cell["access"] = "partial" if any(match == "scoped" for match, _ in allows) else "conditional"
    limits = [_scope(rule) for match, rule in allows if match in ("scoped", "conditional")]
    if limits and not full_allow:
        cell["allowWhere"] = limits
    if denies:
        cell["denyWhere"] = [_scope(rule) for _, rule in denies]
    if approximate:
        cell["approximate"] = True
    return cell


def _utc(value: str) -> datetime:
    moment = datetime.fromisoformat(value)
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def _window(entry: dict[str, Any], now: datetime) -> dict[str, Any]:
    """A grant's time window; Infisical stops honouring a temporary grant at its end time.

    expired is None for a temporary grant with no end time: whether it still applies is unknown.
    """
    if not entry.get("isTemporary"):
        return {"isTemporary": False, "expired": False}
    end = entry.get("temporaryAccessEndTime")
    return {
        "isTemporary": True,
        "temporaryAccessStartTime": entry.get("temporaryAccessStartTime"),
        "temporaryAccessEndTime": end,
        "expired": None if end is None else _utc(end) <= now,
    }


def _unavailable(source: str, reason: str) -> dict[str, Any]:
    """Stands in for rules the API did not return, so every cell they could touch says verify."""
    return {"subject": "secrets", "action": [*SECRET_ACTIONS, "read"], "source": source, "unavailable": reason}


def _grant(
    source: str,
    entry: dict[str, Any],
    permissions: list[dict[str, Any]] | None,
    now: datetime,
    rules: list[dict[str, Any]],
) -> dict[str, Any]:
    """Resolve one role or privilege grant, adding its rules to `rules` unless it has expired."""
    window = _window(entry, now)
    if window["expired"] is None:
        rules.append(_unavailable(source, f"{source} is temporary but has no end time, so it may still apply"))
    elif not window["expired"]:
        if permissions is None:
            rules.append(_unavailable(source, f"permissions of {source} were not returned by the API"))
        else:
            rules.extend({**rule, "source": source} for rule in permissions)
    return window


def _role_slug(entry: dict[str, Any]) -> str | None:
    return entry.get("customRoleSlug") if entry.get("role") == "custom" else entry.get("role")


def normalise_principal(
    kind: str,
    principal_id: str,
    name: str,
    role_entries: list[dict[str, Any]],
    role_permissions: dict[str, list[dict[str, Any]]],
    privileges: list[dict[str, Any]] | None,
    now: datetime,
) -> dict[str, Any]:
    """One user, identity or group with its grants and the secrets rules they add up to.

    Expired temporary grants are listed but contribute no rules. A role missing from
    role_permissions, a privilege without permissions, or privileges=None (could not be read) each
    become a placeholder rule that turns every cell it could touch into verify.
    """
    rules: list[dict[str, Any]] = []
    roles = []
    for entry in role_entries:
        slug = _role_slug(entry)
        roles.append({"slug": slug, **_grant(f"role:{slug}", entry, role_permissions.get(slug), now, rules)})
    principal: dict[str, Any] = {"type": kind, "id": principal_id, "name": name, "roles": roles}
    if kind == "identity":
        if privileges is None:
            rules.append(_unavailable("privileges", "the identity's additional privileges could not be read"))
        principal["privileges"] = (
            None
            if privileges is None
            else [
                {
                    "slug": privilege.get("slug"),
                    **_grant(f"privilege:{privilege.get('slug')}", privilege, privilege.get("permissions"), now, rules),
                    "permissions": privilege.get("permissions"),
                }
                for privilege in privileges
            ]
        )
    principal["secretsRules"] = [rule for rule in rules if "secrets" in _as_list(rule.get("subject"))]
    return principal


def folder_paths(folders: list[dict[str, Any]]) -> list[str]:
    """Absolute paths of a recursive folder listing, rebuilt from parentId links, root included."""
    by_id = {folder["id"]: folder for folder in folders}

    def path(folder: dict[str, Any]) -> str:
        if not folder.get("parentId"):
            return ""
        parent = by_id.get(folder["parentId"])
        return (path(parent) if parent else "") + "/" + folder["name"]

    return sorted({"/"} | {path(f) for f in folders if f.get("parentId") and not f.get("isReserved")})


def secrets_access(
    principals: list[dict[str, Any]], environments: list[str], folders: dict[str, list[str]] | None = None
) -> dict[str, list[dict[str, Any]]]:
    """Per environment, every principal holding a secrets action there and how.

    Where `folders` has the environment's folder paths, each cell short of full also lists the
    folders by the access level it resolves to there.
    """
    matrix: dict[str, list[dict[str, Any]]] = {}
    for environment in environments:
        rows = []
        for principal in principals:
            rules = principal["secretsRules"]
            actions = {}
            for action in SECRET_ACTIONS:
                cell = evaluate_cell(rules, action, environment)
                if cell is None:
                    continue
                if cell["access"] != "full" and folders and environment in folders:
                    breakdown: dict[str, list[str]] = {}
                    for path in folders[environment]:
                        at_path = evaluate_cell(rules, action, environment, path)
                        if at_path is not None:
                            breakdown.setdefault(at_path["access"], []).append(path)
                    cell["folders"] = breakdown
                actions[action] = cell
            if actions:
                rows.append({key: principal[key] for key in ("type", "id", "name")} | {"actions": actions})
        matrix[environment] = rows
    return matrix


def project_findings(
    principals: list[dict[str, Any]], matrix: dict[str, list[dict[str, Any]]], custom_roles: list[str]
) -> list[str]:
    """One line per risky or stale grant, naming the principal and where the grant comes from."""
    findings: list[str] = []
    held: set[str | None] = set()
    for principal in principals:
        label = f"{principal['type']}:{principal['name']}"
        privileges = principal.get("privileges") or []
        active = {grant["slug"] for grant in principal["roles"] if not grant["expired"]}
        held |= active
        if "admin" in active:
            findings.append(f"admin role: {label} (role:admin)")
        if (
            active == {"no-access"}
            and principal.get("privileges", []) is not None
            and all(privilege["expired"] for privilege in privileges)
        ):
            findings.append(f"no-access only: {label} (role:no-access)")
        grants = [(f"role:{g['slug']}", g) for g in principal["roles"]] + [
            (f"privilege:{p['slug']}", p) for p in privileges
        ]
        findings += [
            f"expired temporary grant still listed: {label} ({source}, ended {grant['temporaryAccessEndTime']})"
            for source, grant in grants
            if grant["expired"]
        ]
        findings += [f"additional privilege: {label} (privilege:{privilege['slug']})" for privilege in privileges]
        legacy = sorted(
            {
                rule["source"]
                for rule in principal["secretsRules"]
                if "unavailable" not in rule and "read" in _as_list(rule.get("action"))
            }
        )
        findings += [f"legacy secrets.read: {label} ({source})" for source in legacy]
    for environment, rows in matrix.items():
        for row in rows:
            cell = row["actions"].get("readValue")
            if cell and cell["access"] == "full":
                findings.append(
                    f"unrestricted readValue: {row['type']}:{row['name']} in {environment} ({', '.join(cell['via'])})"
                )
    findings += [f"role nobody holds: role:{slug}" for slug in custom_roles if slug not in held]
    return findings


def org_findings(principals: list[dict[str, Any]]) -> list[str]:
    """One line per org admin, custom org role, and pending or inactive member."""
    findings: list[str] = []
    for principal in principals:
        label = f"{principal['type']}:{principal['name']}"
        role = principal["orgRole"]
        if role == "admin":
            findings.append(f"{'identity with org admin' if principal['type'] == 'identity' else 'org admin'}: {label}")
        elif role not in PREDEFINED_ORG_ROLES:
            findings.append(f"custom org role: {label} (role:{role})")
        if principal.get("status") == "invited":
            findings.append(f"pending invitation: {label}")
        if principal.get("isActive") is False:
            findings.append(f"inactive member: {label}")
    return findings


def _org_role(entry: dict[str, Any], slug_by_id: dict[str, str]) -> str:
    """An org membership's role slug; custom roles are named only by roleId."""
    return slug_by_id.get(entry.get("roleId") or "", "custom") if entry["role"] == "custom" else entry["role"]


def _group_member(member: dict[str, Any]) -> dict[str, Any]:
    if member.get("type") == "machineIdentity":
        identity = member.get("machineIdentity") or {}
        return {"type": "identity", "id": identity.get("id"), "name": identity.get("name")}
    user = member.get("user") or {}
    return {"type": "user", "id": user.get("id"), "name": user.get("email") or user.get("username")}


def _role_definitions(slugs: list[str], details: list[Any]) -> dict[str, dict[str, Any]]:
    """Role slug -> its permissions, or a marker where the by-slug read failed or returned none."""
    return {
        slug: {"permissions": detail["role"]["permissions"]}
        if detail and "permissions" in (detail.get("role") or {})
        else {"permissionsUnavailable": True}
        for slug, detail in zip(slugs, details, strict=True)
    }


async def _paged(client: InfisicalClient, path: str, key: str, limit: int) -> list[dict[str, Any]]:
    """Every item of an offset-paginated listing."""
    items: list[dict[str, Any]] = []
    while True:
        page = await client.request("GET", path, params={"offset": len(items), "limit": limit})
        batch = page.get(key) or []
        items += batch
        if not batch or len(items) >= page.get("totalCount", 0):
            return items


async def _optional(request: Awaitable[Any], missing: list[str], what: str) -> Any:
    """Await a request whose failure is reported under notCollected instead of failing the audit."""
    try:
        return await request
    except InfisicalError as exc:
        missing.append(f"{what}: HTTP {exc.status} {exc.message}")
        return None


async def _identity_privileges(
    client: InfisicalClient, projectId: str, identityId: str, missing: list[str]
) -> list[dict[str, Any]] | None:
    """An identity's additional privileges with their permissions, which only the by-id read returns."""
    listing = await _optional(
        client.request("GET", PRIVILEGES, params={"projectId": projectId, "identityId": identityId}),
        missing,
        f"additional privileges of identity {identityId}",
    )
    if listing is None:
        return None
    entries = listing.get("privileges") or []
    details = await asyncio.gather(
        *(
            _optional(client.request("GET", f"{PRIVILEGES}/{entry['id']}"), missing, f"privilege:{entry['slug']}")
            for entry in entries
        )
    )
    return [(detail or {}).get("privilege") or entry for entry, detail in zip(entries, details, strict=True)]


def register(registry: ToolRegistry) -> None:
    client = registry.client

    @registry.tool(
        name="audit-project-access",
        toolset="governance",
        min_mode="read-only",
        endpoints=(
            ("GET", "/api/v1/projects/{projectId}"),
            ("GET", "/api/v1/projects/{projectId}/roles"),
            ("GET", "/api/v1/projects/{projectId}/roles/slug/{roleSlug}"),
            ("GET", "/api/v1/projects/{projectId}/memberships"),
            ("GET", "/api/v1/projects/{projectId}/memberships/identities"),
            ("GET", "/api/v1/projects/{projectId}/memberships/groups"),
            ("GET", PRIVILEGES),
            ("GET", f"{PRIVILEGES}/{{id}}"),
            ("GET", "/api/v1/groups/{id}/members"),
            ("GET", "/api/v2/folders"),
        ),
    )
    async def audit_project_access(
        projectId: str,
        environment: Annotated[str | None, Field(description="Environment slug to limit the matrix to.")] = None,
        includeFolders: Annotated[
            bool,
            Field(description="Also resolve path rules against every folder; one extra request per environment."),
        ] = False,
        expandGroups: Annotated[
            bool, Field(description="Also list the users and machine identities in each member group.")
        ] = False,
    ) -> dict[str, Any]:
        """Report who can reach which secrets in a project, per environment.

        Collects the project's roles, its user, identity and group memberships and every
        identity's additional privileges, then evaluates the secrets rules for describeSecret,
        readValue, create, edit and delete. In secretsAccess each cell's access is full, partial
        (narrowed by allowWhere/denyWhere, quoted verbatim), conditional (depends on secret name
        or tags) or verify (cannot be decided; see reason). The last matching rule wins, as in
        Infisical; a cell that turns on the order of two roles' rules is verify. Glob matches are
        approximate. Expired temporary grants are listed but grant nothing, and group members
        inherit the group's cells. principals[].secretsRules holds the secrets rules only;
        project.roles holds each role's full permission set. findings flags risky or stale grants;
        notCollected names what the API does not expose or what could not be read. Issues GET
        requests only.
        """
        now = datetime.now(UTC)
        missing: list[str] = []
        base = f"/api/v1/projects/{projectId}"
        project_body, role_body, user_body, group_body, identities = await asyncio.gather(
            client.request("GET", base),
            client.request("GET", f"{base}/roles"),
            client.request("GET", f"{base}/memberships"),
            client.request("GET", f"{base}/memberships/groups"),
            _paged(client, f"{base}/memberships/identities", "identityMemberships", 1000),
        )
        project = project_body.get("project") or {}
        environments = [env["slug"] for env in project.get("environments") or []]
        if environment is not None:
            if environment not in environments:
                raise ValueError(
                    f"Environment {environment!r} is not in this project; it has: {', '.join(environments)}"
                )
            environments = [environment]
        users = user_body.get("memberships") or []
        groups = group_body.get("groupMemberships") or []
        listed = [role["slug"] for role in role_body.get("roles") or []]
        held = {_role_slug(entry) for member in users + groups + identities for entry in member.get("roles") or []}
        slugs = sorted(set(listed) | {slug for slug in held if slug})

        role_details, privilege_sets, group_members, folder_listings = await asyncio.gather(
            asyncio.gather(
                *(
                    _optional(
                        client.request("GET", f"{base}/roles/slug/{slug}"), missing, f"permissions of role:{slug}"
                    )
                    for slug in slugs
                )
            ),
            asyncio.gather(*(_identity_privileges(client, projectId, m["identityId"], missing) for m in identities)),
            asyncio.gather(
                *(
                    _optional(
                        _paged(client, f"/api/v1/groups/{m['groupId']}/members", "members", 100),
                        missing,
                        f"members of group {m['group']['name']}",
                    )
                    for m in (groups if expandGroups else [])
                )
            ),
            asyncio.gather(
                *(
                    _optional(
                        client.request(
                            "GET",
                            "/api/v2/folders",
                            params={"projectId": projectId, "environment": env, "path": "/", "recursive": True},
                        ),
                        missing,
                        f"folders of {env}",
                    )
                    for env in (environments if includeFolders else [])
                )
            ),
        )
        roles = _role_definitions(slugs, role_details)
        role_permissions = {slug: role["permissions"] for slug, role in roles.items() if "permissions" in role}

        group_principals = [
            normalise_principal("group", m["groupId"], m["group"]["name"], m["roles"], role_permissions, [], now)
            for m in groups
        ]
        if expandGroups:
            for principal, members in zip(group_principals, group_members, strict=True):
                principal["members"] = None if members is None else [_group_member(member) for member in members]
        elif groups:
            missing.append("Group members: pass expandGroups=true to list who inherits each group's access.")
        principals = (
            [
                normalise_principal(
                    "user",
                    m["user"]["id"],
                    m["user"].get("email") or m["user"]["username"],
                    m["roles"],
                    role_permissions,
                    [],
                    now,
                )
                for m in users
            ]
            + [
                normalise_principal(
                    "identity", m["identityId"], m["identity"]["name"], m["roles"], role_permissions, privileges, now
                )
                for m, privileges in zip(identities, privilege_sets, strict=True)
            ]
            + group_principals
        )
        principals.sort(key=lambda p: (p["type"], p["name"] or "", p["id"]))

        folders = None
        if includeFolders:
            folders = {
                env: folder_paths(listing.get("folders") or [])
                for env, listing in zip(environments, folder_listings, strict=True)
                if listing is not None
            }
        matrix = secrets_access(principals, environments, folders)
        custom_roles = [slug for slug in listed if slug not in PREDEFINED_PROJECT_ROLES]
        return {
            "project": {
                **{key: project.get(key) for key in ("id", "name", "slug", "orgId")},
                "environments": environments,
                "roles": roles,
            },
            "principals": principals,
            "secretsAccess": matrix,
            "findings": project_findings(principals, matrix, custom_roles),
            "notCollected": [*PROJECT_BLIND_SPOTS, *sorted(missing)],
        }

    @registry.tool(
        name="audit-org-access",
        toolset="governance",
        min_mode="read-only",
        endpoints=(
            ("GET", "/api/v1/organization/roles"),
            ("GET", "/api/v1/organization/roles/slug/{roleSlug}"),
            ("GET", "/api/v2/organizations/{organizationId}/memberships"),
            ("GET", "/api/v2/organizations/{orgId}/identity-memberships"),
            ("GET", "/api/v1/groups"),
            ("GET", "/api/v1/groups/{id}/members"),
        ),
    )
    async def audit_org_access() -> dict[str, Any]:
        """Report every organization member's org role, with findings.

        Covers users, machine identities and groups (with their members), plus each org role's
        permissions, and flags org admins, identities holding org admin, custom org roles and
        pending or inactive members. Org admins can grant themselves access to any project, so
        this is the list to review before any per-project audit. Issues GET requests only.
        """
        missing: list[str] = []
        role_list = (await client.request("GET", "/api/v1/organization/roles")).get("roles") or []
        if not role_list:
            raise ValueError("The organization roles response was empty, so the organization id is unknown")
        orgId = role_list[0]["orgId"]
        slugs = [role["slug"] for role in role_list]
        role_details, users, identities, groups = await asyncio.gather(
            asyncio.gather(
                *(
                    _optional(
                        client.request("GET", f"/api/v1/organization/roles/slug/{slug}"),
                        missing,
                        f"permissions of role:{slug}",
                    )
                    for slug in slugs
                )
            ),
            client.request("GET", f"/api/v2/organizations/{orgId}/memberships"),
            _paged(client, f"/api/v2/organizations/{orgId}/identity-memberships", "identityMemberships", 20000),
            _optional(client.request("GET", "/api/v1/groups"), missing, "groups"),
        )
        groups = groups if isinstance(groups, list) else []
        group_members = await asyncio.gather(
            *(
                _optional(
                    _paged(client, f"/api/v1/groups/{group['id']}/members", "members", 100),
                    missing,
                    f"members of group {group['name']}",
                )
                for group in groups
            )
        )
        slug_by_id = {role["id"]: role["slug"] for role in role_list}
        principals = (
            [
                {
                    "type": "user",
                    "id": m["user"]["id"],
                    "name": m["user"].get("email") or m["user"]["username"],
                    "orgRole": _org_role(m, slug_by_id),
                    "status": m.get("status"),
                    "isActive": m.get("isActive", True),
                }
                for m in users.get("users") or []
            ]
            + [
                {
                    "type": "identity",
                    "id": m["identityId"],
                    "name": m["identity"]["name"],
                    "orgRole": _org_role(m, slug_by_id),
                }
                for m in identities
            ]
            + [
                {
                    "type": "group",
                    "id": group["id"],
                    "name": group["name"],
                    "orgRole": _org_role(group, slug_by_id),
                    "members": None if members is None else [_group_member(member) for member in members],
                }
                for group, members in zip(groups, group_members, strict=True)
            ]
        )
        principals.sort(key=lambda p: (p["type"], p["name"] or "", p["id"]))
        return {
            "organization": {"id": orgId, "roles": _role_definitions(slugs, role_details)},
            "principals": principals,
            "findings": org_findings(principals),
            "notCollected": [*ORG_BLIND_SPOTS, *sorted(missing)],
        }
