from datetime import UTC, datetime

import httpx
import pytest
import respx
from mcp.server.mcpserver import MCPServer

from infisical_mcp.client import InfisicalClient
from infisical_mcp.config import Config
from infisical_mcp.registry import ToolRegistry
from infisical_mcp.tools import access

HOST = "https://app.infisical.com"
PROJECT = f"{HOST}/api/v1/projects/p1"
NOW = datetime(2026, 10, 15, 12, 0, tzinfo=UTC)
ALL = ["describeSecret", "readValue", "create", "edit", "delete"]


def make_registry(mode="read-only"):
    config = Config.from_env(
        {
            "INFISICAL_AUTH_METHOD": "access-token",
            "INFISICAL_TOKEN": "st.abc",
            "INFISICAL_MCP_MODE": mode,
            "INFISICAL_MCP_TOOLSETS": "governance",
        }
    )
    registry = ToolRegistry(MCPServer("test"), InfisicalClient(config), config)
    access.register(registry)
    return registry


def tool(registry, name):
    return registry.handler(name)


def rule(action, conditions=None, inverted=False, source="role:dev"):
    entry = {"subject": "secrets", "action": action, "source": source}
    if conditions is not None:
        entry["conditions"] = conditions
    if inverted:
        entry["inverted"] = True
    return entry


def access_of(cell):
    return None if cell is None else cell["access"]


def test_both_audits_register_in_read_only_mode():
    assert make_registry("read-only").registered_names() == ["audit-project-access", "audit-org-access"]


def test_both_audits_declare_only_get_endpoints():
    assert {method for spec in make_registry().specs for method, _ in spec.endpoints} == {"GET"}


@pytest.mark.parametrize(
    ("pattern", "path", "expected"),
    [
        ("/app/**", "/app", True),
        ("/app/**", "/app/db/creds", True),
        ("/app/**", "/application", False),
        ("/app/*", "/app/db", True),
        ("/app/*", "/app/db/creds", False),
        ("/app/**/db", "/app/db", True),
        ("/app/**/db", "/app/eu/west/db", True),
        ("/app/?", "/app/x", True),
        ("/app/?", "/app/xy", False),
        ("/a.b", "/aXb", False),
        ("**", "/any/depth", True),
    ],
)
def test_glob_translation(pattern, path, expected):
    assert (access.glob_to_regex(pattern).fullmatch(path) is not None) is expected


def test_unsupported_glob_syntax_is_not_guessed():
    assert access.glob_to_regex("/app/{a,b}") is None
    assert access.eval_condition("/app/a", {"$glob": "/app/{a,b}"}) == (None, True)


@pytest.mark.parametrize(
    ("value", "condition", "expected"),
    [
        ("prod", "prod", True),
        ("prod", {"$eq": "prod"}, True),
        ("dev", {"$eq": "prod"}, False),
        ("dev", {"$ne": "prod"}, True),
        ("prod", {"$ne": "prod"}, False),
        ("staging", {"$in": ["dev", "staging"]}, True),
        ("prod", {"$in": ["dev", "staging"]}, False),
        ("prod-eu", {"$glob": "prod-*"}, True),
        ("dev", {"$glob": "prod-*"}, False),
        ("prod", {"$ne": "dev", "$in": ["prod"]}, True),
        ("prod", {"$regex": "p.*"}, None),
    ],
)
def test_condition_operators(value, condition, expected):
    assert access.eval_condition(value, condition)[0] is expected


APP = {"secretPath": {"$glob": "/app/**"}}


@pytest.mark.parametrize(
    ("rules", "action", "env", "path", "expected"),
    [
        ([rule(["readValue"])], "readValue", "prod", None, "full"),
        ([rule("readValue", {"environment": {"$eq": "prod"}})], "readValue", "dev", None, None),
        ([rule("readValue", {"environment": {"$in": ["dev", "qa"]}})], "readValue", "qa", None, "full"),
        ([rule("readValue", {"environment": {"$ne": "prod"}})], "readValue", "prod", None, None),
        ([rule("readValue", {"environment": {"$glob": "prod-*"}})], "readValue", "prod-eu", None, "full"),
        # legacy read is describeSecret + readValue and nothing more
        ([rule("read")], "describeSecret", "prod", None, "full"),
        ([rule("read")], "readValue", "prod", None, "full"),
        ([rule("read")], "create", "prod", None, None),
        ([{"subject": "secret-folders", "action": "create", "source": "role:dev"}], "create", "prod", None, None),
        # read and readValue are checked apart and either grants, so a deny on one leaves the other standing
        ([rule("read"), rule("readValue", inverted=True)], "readValue", "prod", None, "full"),
        ([rule("readValue"), rule("read", inverted=True)], "readValue", "prod", None, "full"),
        ([rule("read"), rule("read", inverted=True)], "describeSecret", "prod", None, None),
        ([rule("read", APP), rule("readValue", {"secretPath": "/web"})], "readValue", "prod", None, "partial"),
        (
            [rule("read", APP), rule("readValue"), rule("readValue", {"secretPath": "/v"}, inverted=True)],
            "readValue",
            "prod",
            None,
            "verify",
        ),
        # a path limit is partial until a folder is named
        ([rule("readValue", APP)], "readValue", "prod", None, "partial"),
        ([rule("readValue", APP)], "readValue", "prod", "/app/db", "full"),
        ([rule("readValue", APP)], "readValue", "prod", "/web", None),
        # per-secret conditions cannot be resolved per folder
        ([rule("readValue", {"secretName": {"$glob": "DB_*"}})], "readValue", "prod", "/", "conditional"),
        ([rule("readValue", {"secretTags": {"$in": ["pci"]}})], "readValue", "prod", None, "conditional"),
        # the last match wins: a deny cancels the allows before it, an allow the denies before it
        ([rule("readValue"), rule("readValue", inverted=True)], "readValue", "prod", None, None),
        ([rule("readValue", inverted=True), rule("readValue")], "readValue", "prod", None, "full"),
        (
            [rule("readValue", {"secretPath": "/v"}, inverted=True), rule("readValue")],
            "readValue",
            "prod",
            None,
            "full",
        ),
        # privileges apply after roles, but two roles have no fixed order
        (
            [rule("readValue", inverted=True), rule("readValue", source="privilege:p")],
            "readValue",
            "prod",
            None,
            "full",
        ),
        ([rule("readValue"), rule("readValue", inverted=True, source="role:x")], "readValue", "prod", None, "verify"),
        # a deny that only a $glob makes unconditional is not trusted to cancel anything
        (
            [rule("readValue"), rule("readValue", {"environment": {"$glob": "pro*"}}, inverted=True)],
            "readValue",
            "prod",
            None,
            "verify",
        ),
        # a deny scoped to another environment does not apply
        (
            [rule("readValue"), rule("readValue", {"environment": "prod"}, inverted=True)],
            "readValue",
            "prod",
            None,
            None,
        ),
        (
            [rule("readValue"), rule("readValue", {"environment": "prod"}, inverted=True)],
            "readValue",
            "dev",
            None,
            "full",
        ),
        # a full allow narrowed by a path deny is partial, and resolves per folder
        (
            [rule("readValue"), rule("readValue", {"secretPath": "/v"}, inverted=True)],
            "readValue",
            "prod",
            None,
            "partial",
        ),
        ([rule("readValue"), rule("readValue", {"secretPath": "/v"}, inverted=True)], "readValue", "prod", "/v", None),
        # both partial: not decidable without guessing
        (
            [rule("readValue", APP), rule("readValue", {"secretPath": "/app/v"}, inverted=True)],
            "readValue",
            "p",
            None,
            "verify",
        ),
        ([rule("readValue", {"environment": {"$regex": "p.*"}})], "readValue", "prod", None, "verify"),
    ],
)
def test_cell_evaluation(rules, action, env, path, expected):
    assert access_of(access.evaluate_cell(rules, action, env, path)) == expected


def test_a_partial_cell_quotes_its_constraints_verbatim():
    cell = access.evaluate_cell(
        [
            rule("readValue", {"environment": "prod", **APP}),
            rule("readValue", {"secretPath": "/app/vault"}, inverted=True, source="privilege:lock"),
        ],
        "readValue",
        "prod",
    )
    assert cell == {
        "via": ["role:dev"],
        "access": "verify",
        "reason": "allow and deny rules both apply only partially",
        "allowWhere": [{"source": "role:dev", **APP}],
        "denyWhere": [{"source": "privilege:lock", "secretPath": "/app/vault"}],
    }


def test_read_and_readvalue_that_both_fall_short_are_quoted_apart():
    cell = access.evaluate_cell(
        [rule("read", APP), rule("readValue"), rule("readValue", {"secretPath": "/v"}, inverted=True)],
        "readValue",
        "prod",
    )
    assert cell["byAction"]["read"]["allowWhere"] == [{"source": "role:dev", **APP}]
    assert cell["byAction"]["readValue"]["denyWhere"] == [{"source": "role:dev", "secretPath": "/v"}]


def test_an_override_that_rests_on_unknown_order_or_a_glob_says_why():
    across_roles = access.evaluate_cell(
        [rule("readValue"), rule("readValue", inverted=True, source="role:x")], "readValue", "prod"
    )
    assert across_roles == {
        "via": ["role:dev"],
        "access": "verify",
        "reason": "role:x overrides role:dev only if Infisical applies it last, "
        "and Infisical fixes no order between roles or between privileges",
    }

    principal = {
        "type": "user",
        "id": "u1",
        "name": "a@x",
        "secretsRules": [rule("readValue"), rule("readValue", {"secretPath": {"$glob": "/vault/**"}}, inverted=True)],
    }
    cell = access.secrets_access([principal], ["prod"], {"prod": ["/", "/vault"]})["prod"][0]["actions"]["readValue"]
    assert cell["folders"] == {"full": ["/"], "verify": ["/vault"]}
    vault = access.evaluate_cell(principal["secretsRules"], "readValue", "prod", "/vault")
    assert vault["approximate"] is True
    assert "$glob" in vault["reason"]


def test_glob_results_are_marked_approximate():
    assert access.evaluate_cell([rule("readValue", APP)], "readValue", "prod", "/app/x")["approximate"] is True
    assert "approximate" not in access.evaluate_cell([rule("readValue", APP)], "readValue", "prod")


def test_an_expired_temporary_role_is_listed_but_grants_nothing():
    principal = access.normalise_principal(
        "user",
        "u1",
        "a@x",
        [
            {"role": "viewer", "isTemporary": True, "temporaryAccessEndTime": "2026-10-02T00:00:00Z"},
            {
                "role": "custom",
                "customRoleSlug": "dev",
                "isTemporary": True,
                "temporaryAccessEndTime": "2026-10-16T00:00:00.000Z",
            },
            {"role": "member", "isTemporary": True, "temporaryAccessEndTime": None},
        ],
        {"viewer": [{"subject": "secrets", "action": ["read"]}], "dev": [{"subject": "secrets", "action": ["create"]}]},
        [],
        NOW,
    )
    assert [(r["slug"], r["expired"]) for r in principal["roles"]] == [
        ("viewer", True),
        ("dev", False),
        ("member", None),
    ]
    # A temporary grant without an end time may still apply, so it must not be dropped silently.
    assert [r["source"] for r in principal["secretsRules"]] == ["role:dev", "role:member"]
    assert access.evaluate_cell(principal["secretsRules"], "readValue", "prod")["access"] == "verify"


def test_a_role_without_returned_permissions_makes_every_cell_verify():
    principal = access.normalise_principal("user", "u1", "a@x", [{"role": "admin", "isTemporary": False}], {}, [], NOW)
    cells = [access.evaluate_cell(principal["secretsRules"], action, "prod") for action in ALL]
    assert {cell["access"] for cell in cells} == {"verify"}
    assert "role:admin" in cells[0]["reason"]


def test_an_unreadable_role_also_covers_the_legacy_read():
    principal = access.normalise_principal(
        "user",
        "u1",
        "a@x",
        [{"role": "admin", "isTemporary": False}, {"role": "viewer", "isTemporary": False}],
        {"viewer": [{"subject": "secrets", "action": ["read"]}]},
        [],
        NOW,
    )
    assert access_of(access.evaluate_cell(principal["secretsRules"], "readValue", "prod")) == "verify"
    assert access.project_findings([principal], {}, []) == [
        "admin role: user:a@x (role:admin)",
        "legacy secrets.read: user:a@x (role:viewer)",
    ]


def test_unreadable_identity_privileges_make_every_cell_verify():
    principal = access.normalise_principal(
        "identity", "i1", "ci", [{"role": "no-access", "isTemporary": False}], {"no-access": []}, None, NOW
    )
    assert principal["privileges"] is None
    assert access_of(access.evaluate_cell(principal["secretsRules"], "delete", "prod")) == "verify"
    assert access.project_findings([principal], {}, []) == []


def test_folder_paths_are_rebuilt_from_parent_links():
    folders = [
        {"id": "root", "name": "root", "parentId": None},
        {"id": "a", "name": "app", "parentId": "root"},
        {"id": "b", "name": "db", "parentId": "a"},
        {"id": "r", "name": "reserved", "parentId": "root", "isReserved": True},
    ]
    assert access.folder_paths(folders) == ["/", "/app", "/app/db"]
    assert access.folder_paths(folders[1:3]) == ["/", "/app", "/app/db"]


def test_the_folder_breakdown_resolves_what_the_environment_cell_cannot():
    principal = {
        "type": "user",
        "id": "u1",
        "name": "a@x",
        "secretsRules": [rule("readValue", APP), rule("readValue", {"secretPath": "/app/vault"}, inverted=True)],
    }
    matrix = access.secrets_access([principal], ["prod"], {"prod": ["/", "/app", "/app/db", "/app/vault"]})
    cell = matrix["prod"][0]["actions"]["readValue"]
    assert cell["access"] == "verify"
    assert cell["folders"] == {"full": ["/app", "/app/db"]}


def test_project_findings():
    permissions = {
        "admin": [{"subject": "secrets", "action": ALL}],
        "legacy": [{"subject": "secrets", "action": ["read"], "conditions": {"environment": "dev"}}],
        "no-access": [],
    }

    def grant(role, **window):
        return {"role": "custom", "customRoleSlug": role, **window} if role == "legacy" else {"role": role, **window}

    principals = [
        access.normalise_principal("user", "u1", "boss@x", [grant("admin")], permissions, [], NOW),
        access.normalise_principal("user", "u2", "old@x", [grant("legacy")], permissions, [], NOW),
        access.normalise_principal("user", "u3", "none@x", [grant("no-access")], permissions, [], NOW),
        access.normalise_principal(
            "identity",
            "i1",
            "ci",
            [grant("legacy", isTemporary=True, temporaryAccessEndTime="2026-01-01T00:00:00Z")],
            permissions,
            [{"slug": "break-glass", "permissions": []}],
            NOW,
        ),
    ]
    matrix = access.secrets_access(principals, ["dev", "prod"])
    assert access.project_findings(principals, matrix, ["legacy", "unused"]) == [
        "admin role: user:boss@x (role:admin)",
        "legacy secrets.read: user:old@x (role:legacy)",
        "no-access only: user:none@x (role:no-access)",
        "expired temporary grant still listed: identity:ci (role:legacy, ended 2026-01-01T00:00:00Z)",
        "additional privilege: identity:ci (privilege:break-glass)",
        "unrestricted readValue: user:boss@x in dev (role:admin)",
        "unrestricted readValue: user:old@x in dev (role:legacy)",
        "unrestricted readValue: user:boss@x in prod (role:admin)",
        "role nobody holds: role:unused",
    ]


def ok(body):
    return httpx.Response(200, json=body)


ROLE_PERMISSIONS = {
    "dev-read": [
        {
            "subject": "secrets",
            "action": ["describeSecret", "readValue"],
            "conditions": {"environment": {"$eq": "dev"}, **APP},
        },
        {"subject": "secret-folders", "action": ["create"]},
    ],
    "member": [{"subject": "secrets", "action": ["read", "create", "edit", "delete"]}],
    "viewer": [{"subject": "secrets", "action": ["describeSecret", "readValue"]}],
    "no-access": [],
    "unused": [],
}


def privileges_for(request):
    if request.url.params["identityId"] == "i-deploy":
        return ok({"privileges": [{"id": "pr1", "slug": "hotfix"}]})
    return ok({"privileges": []})


def folders_for(request):
    name = {"dev": "app", "prod": "hotfix"}[request.url.params["environment"]]
    return ok({"folders": [{"id": f"f-{name}", "name": name, "parentId": "root"}]})


def mock_project():
    respx.get(PROJECT).mock(
        return_value=ok(
            {
                "project": {
                    "id": "p1",
                    "name": "Payments",
                    "slug": "payments",
                    "orgId": "o1",
                    "environments": [
                        {"slug": "dev", "name": "Dev", "id": "e1"},
                        {"slug": "prod", "name": "Prod", "id": "e2"},
                    ],
                }
            }
        )
    )
    respx.get(f"{PROJECT}/roles").mock(
        return_value=ok(
            {"roles": [{"slug": slug} for slug in ["admin", "dev-read", "member", "no-access", "unused", "viewer"]]}
        )
    )
    for slug, permissions in ROLE_PERMISSIONS.items():
        respx.get(f"{PROJECT}/roles/slug/{slug}").mock(
            return_value=ok({"role": {"slug": slug, "permissions": permissions}})
        )
    respx.get(f"{PROJECT}/roles/slug/admin").mock(return_value=httpx.Response(404, json={"message": "Role not found"}))
    respx.get(f"{PROJECT}/memberships").mock(
        return_value=ok(
            {
                "memberships": [
                    {
                        "user": {"id": "u1", "username": "alice", "email": "alice@x"},
                        "roles": [{"role": "admin", "isTemporary": False}],
                    },
                    {
                        "user": {"id": "u2", "username": "bob", "email": "bob@x"},
                        "roles": [{"role": "custom", "customRoleSlug": "dev-read", "isTemporary": False}],
                    },
                ]
            }
        )
    )
    identities = respx.get(f"{PROJECT}/memberships/identities").mock(
        side_effect=[
            ok(
                {
                    "identityMemberships": [
                        {
                            "identityId": "i-ci",
                            "identity": {"name": "ci"},
                            "roles": [
                                {
                                    "role": "member",
                                    "isTemporary": True,
                                    "temporaryAccessEndTime": "2026-09-01T00:00:00Z",
                                }
                            ],
                        }
                    ],
                    "totalCount": 2,
                }
            ),
            ok(
                {
                    "identityMemberships": [
                        {
                            "identityId": "i-deploy",
                            "identity": {"name": "deployer"},
                            "roles": [{"role": "no-access", "isTemporary": False}],
                        }
                    ],
                    "totalCount": 2,
                }
            ),
        ]
    )
    respx.get(f"{PROJECT}/memberships/groups").mock(
        return_value=ok(
            {
                "groupMemberships": [
                    {"groupId": "g1", "group": {"name": "ops"}, "roles": [{"role": "viewer", "isTemporary": False}]}
                ]
            }
        )
    )
    respx.get(f"{HOST}/api/v2/identity-project-additional-privilege").mock(side_effect=privileges_for)
    respx.get(f"{HOST}/api/v2/identity-project-additional-privilege/pr1").mock(
        return_value=ok(
            {
                "privilege": {
                    "id": "pr1",
                    "slug": "hotfix",
                    "isTemporary": False,
                    "permissions": [
                        {
                            "subject": "secrets",
                            "action": "readValue",
                            "conditions": {"environment": "prod", "secretPath": "/hotfix"},
                        }
                    ],
                }
            }
        )
    )
    respx.get(f"{HOST}/api/v1/groups/g1/members").mock(
        return_value=ok(
            {
                "members": [
                    {"type": "user", "user": {"id": "u3", "username": "carol", "email": "carol@x"}},
                    {"type": "machineIdentity", "machineIdentity": {"id": "i9", "name": "bot"}},
                ],
                "totalCount": 2,
            }
        )
    )
    respx.get(f"{HOST}/api/v2/folders").mock(side_effect=folders_for)
    return identities


@respx.mock
async def test_project_audit_end_to_end():
    identities = mock_project()
    result = await tool(make_registry(), "audit-project-access")(projectId="p1", includeFolders=True, expandGroups=True)

    assert {call.request.method for call in respx.calls} == {"GET"}
    assert identities.calls[1].request.url.params["offset"] == "1"
    assert result["project"]["environments"] == ["dev", "prod"]
    assert result["project"]["roles"]["admin"] == {"permissionsUnavailable": True}
    assert "permissions of role:admin: HTTP 404 Role not found" in result["notCollected"]

    principals = {f"{p['type']}:{p['name']}": p for p in result["principals"]}
    assert list(principals) == ["group:ops", "identity:ci", "identity:deployer", "user:alice@x", "user:bob@x"]
    assert principals["group:ops"]["members"] == [
        {"type": "user", "id": "u3", "name": "carol@x"},
        {"type": "identity", "id": "i9", "name": "bot"},
    ]
    assert [r["subject"] for r in principals["user:bob@x"]["secretsRules"]] == ["secrets"]

    dev = {row["name"]: row["actions"] for row in result["secretsAccess"]["dev"]}
    assert set(dev) == {"alice@x", "bob@x", "ops"}
    assert {cell["access"] for cell in dev["alice@x"].values()} == {"verify"}
    assert set(dev["bob@x"]) == {"describeSecret", "readValue"}
    assert dev["bob@x"]["readValue"]["allowWhere"] == [{"source": "role:dev-read", **APP}]
    assert dev["bob@x"]["readValue"]["folders"] == {"full": ["/app"]}
    assert dev["ops"]["readValue"] == {"via": ["role:viewer"], "access": "full"}

    prod = {row["name"]: row["actions"] for row in result["secretsAccess"]["prod"]}
    assert set(prod) == {"alice@x", "deployer", "ops"}
    assert prod["deployer"] == {
        "readValue": {
            "via": ["privilege:hotfix"],
            "access": "partial",
            "allowWhere": [{"source": "privilege:hotfix", "secretPath": "/hotfix"}],
            "folders": {"full": ["/hotfix"]},
        }
    }

    findings = result["findings"]
    assert "admin role: user:alice@x (role:admin)" in findings
    assert "expired temporary grant still listed: identity:ci (role:member, ended 2026-09-01T00:00:00Z)" in findings
    assert "additional privilege: identity:deployer (privilege:hotfix)" in findings
    assert "unrestricted readValue: group:ops in prod (role:viewer)" in findings
    assert "role nobody holds: role:unused" in findings
    assert not any(f.startswith("no-access only") for f in findings)


@respx.mock
async def test_the_environment_filter_narrows_the_matrix_and_the_folder_reads():
    mock_project()
    result = await tool(make_registry(), "audit-project-access")(
        projectId="p1", environment="prod", includeFolders=True
    )

    assert list(result["secretsAccess"]) == ["prod"]
    folder_calls = [c for c in respx.calls if c.request.url.path == "/api/v2/folders"]
    assert [c.request.url.params["environment"] for c in folder_calls] == ["prod"]
    assert folder_calls[0].request.url.params["recursive"] == "true"
    assert "Group members: pass expandGroups=true to list who inherits each group's access." in result["notCollected"]


@respx.mock
async def test_an_unknown_environment_is_rejected():
    mock_project()
    result = await tool(make_registry(), "audit-project-access")(projectId="p1", environment="qa")
    assert "'qa'" in result["error"]["message"]


ORG_ROLES = [
    {"id": "r-admin", "slug": "admin", "orgId": "o1"},
    {"id": "r-member", "slug": "member", "orgId": "o1"},
    {"id": "r-aud", "slug": "auditor", "orgId": "o1"},
]


def mock_org(groups=None):
    respx.get(f"{HOST}/api/v1/organization/roles").mock(return_value=ok({"roles": ORG_ROLES}))
    respx.get(f"{HOST}/api/v1/organization/roles/slug/admin").mock(
        return_value=ok({"role": {"slug": "admin", "permissions": [{"subject": "member", "action": ["create"]}]}})
    )
    respx.get(f"{HOST}/api/v1/organization/roles/slug/member").mock(
        return_value=httpx.Response(403, json={"message": "Forbidden"})
    )
    respx.get(f"{HOST}/api/v1/organization/roles/slug/auditor").mock(
        return_value=ok({"role": {"slug": "auditor", "permissions": []}})
    )

    def user(uid, email, role, **extra):
        return {"user": {"id": uid, "username": email, "email": email}, "role": role, **extra}

    respx.get(f"{HOST}/api/v2/organizations/o1/memberships").mock(
        return_value=ok(
            {
                "users": [
                    user("u1", "alice@x", "admin", status="accepted"),
                    user("u2", "bob@x", "custom", roleId="r-aud", status="accepted"),
                    user("u3", "carol@x", "member", status="invited"),
                    user("u4", "dave@x", "member", status="accepted", isActive=False),
                ]
            }
        )
    )
    respx.get(f"{HOST}/api/v2/organizations/o1/identity-memberships").mock(
        return_value=ok(
            {
                "identityMemberships": [{"identityId": "i1", "role": "admin", "identity": {"name": "terraform"}}],
                "totalCount": 1,
            }
        )
    )
    respx.get(f"{HOST}/api/v1/groups").mock(return_value=groups or ok([{"id": "g1", "name": "ops", "role": "admin"}]))
    respx.get(f"{HOST}/api/v1/groups/g1/members").mock(
        return_value=ok(
            {
                "members": [{"type": "user", "user": {"id": "u1", "username": "alice", "email": "alice@x"}}],
                "totalCount": 1,
            }
        )
    )


@respx.mock
async def test_org_audit_end_to_end():
    mock_org()
    result = await tool(make_registry(), "audit-org-access")()

    assert {call.request.method for call in respx.calls} == {"GET"}
    assert result["organization"]["id"] == "o1"
    assert result["organization"]["roles"]["member"] == {"permissionsUnavailable": True}
    assert "permissions of role:member: HTTP 403 Forbidden" in result["notCollected"]
    assert [(p["type"], p["name"], p["orgRole"]) for p in result["principals"]] == [
        ("group", "ops", "admin"),
        ("identity", "terraform", "admin"),
        ("user", "alice@x", "admin"),
        ("user", "bob@x", "auditor"),
        ("user", "carol@x", "member"),
        ("user", "dave@x", "member"),
    ]
    assert result["principals"][0]["members"] == [{"type": "user", "id": "u1", "name": "alice@x"}]
    assert result["findings"] == [
        "org admin: group:ops",
        "identity with org admin: identity:terraform",
        "org admin: user:alice@x",
        "custom org role: user:bob@x (role:auditor)",
        "pending invitation: user:carol@x",
        "inactive member: user:dave@x",
    ]


@respx.mock
async def test_unreadable_groups_are_reported_not_fatal():
    mock_org(groups=httpx.Response(403, json={"message": "Groups require an enterprise plan"}))
    result = await tool(make_registry(), "audit-org-access")()

    assert [p["type"] for p in result["principals"]] == ["identity", "user", "user", "user", "user"]
    assert "groups: HTTP 403 Groups require an enterprise plan" in result["notCollected"]


@respx.mock
async def test_org_audit_without_roles_cannot_name_the_organization():
    respx.get(f"{HOST}/api/v1/organization/roles").mock(return_value=ok({"roles": []}))
    result = await tool(make_registry(), "audit-org-access")()
    assert "organization id" in result["error"]["message"]
