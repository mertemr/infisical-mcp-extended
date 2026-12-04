import pytest

from infisical_mcp.permissions import (
    PermissionValidationError,
    describe_org_subjects,
    describe_subjects,
    dump_org_permissions,
    validate_permissions,
)


def test_a_plain_permission_round_trips():
    out = validate_permissions([{"subject": "role", "action": ["read", "create"]}])
    assert out == [{"subject": "role", "action": ["read", "create"]}]


def test_a_single_action_string_is_accepted():
    out = validate_permissions([{"subject": "secrets", "action": "readValue"}])
    assert out[0]["action"] == "readValue"


def test_conditions_and_inversion_survive_validation():
    out = validate_permissions(
        [
            {
                "subject": "secrets",
                "action": ["read", "readValue"],
                "inverted": False,
                "conditions": {
                    "environment": {"$eq": "prod"},
                    "secretPath": {"$glob": "/app/**"},
                },
            }
        ]
    )
    assert out[0]["conditions"]["environment"] == {"$eq": "prod"}
    assert out[0]["conditions"]["secretPath"] == {"$glob": "/app/**"}
    assert out[0]["inverted"] is False


def test_a_bare_string_condition_value_is_accepted():
    out = validate_permissions([{"subject": "secrets", "action": "read", "conditions": {"environment": "prod"}}])
    assert out[0]["conditions"]["environment"] == "prod"


def test_unknown_subject_is_rejected():
    with pytest.raises(PermissionValidationError, match="wombat"):
        validate_permissions([{"subject": "wombat", "action": "read"}])


def test_action_from_another_subject_is_rejected():
    with pytest.raises(PermissionValidationError):
        validate_permissions([{"subject": "secrets", "action": "sync-secrets"}])


def test_condition_on_a_subject_that_forbids_conditions_is_rejected():
    with pytest.raises(PermissionValidationError):
        validate_permissions([{"subject": "role", "action": "read", "conditions": {"environment": "prod"}}])


def test_unknown_condition_key_is_rejected():
    with pytest.raises(PermissionValidationError):
        validate_permissions([{"subject": "secrets", "action": "read", "conditions": {"planet": "mars"}}])


def test_unsupported_operator_is_rejected():
    with pytest.raises(PermissionValidationError):
        validate_permissions(
            [
                {
                    "subject": "secrets",
                    "action": "read",
                    "conditions": {"environment": {"$regex": "^prod$"}},
                }
            ]
        )


def test_glob_is_rejected_on_a_key_that_does_not_support_it():
    with pytest.raises(PermissionValidationError):
        validate_permissions(
            [
                {
                    "subject": "secrets",
                    "action": "read",
                    "conditions": {"secretTags": {"$glob": "team-*"}},
                }
            ]
        )


def test_describe_subjects_returns_the_whole_catalog():
    described = describe_subjects()
    assert len(described["subjects"]) == 59
    assert described["operators"]["$glob"]


def test_describe_subjects_can_focus_on_one_subject():
    described = describe_subjects("secrets")
    assert set(described["subjects"]) == {"secrets"}
    assert "readValue" in described["subjects"]["secrets"]["actions"]


def test_the_permission_union_is_not_part_of_the_public_surface():
    import infisical_mcp.permissions as perms

    assert not hasattr(perms, "PermissionInput")


def test_secrets_carries_the_legacy_read_note():
    described = describe_subjects("secrets")["subjects"]["secrets"]
    legacy = described["legacyActions"]["read"]
    assert legacy["supersededBy"] == ["describeSecret", "readValue"]
    assert "describeSecret" in legacy["note"] and "readValue" in legacy["note"]


def test_subjects_without_a_legacy_action_have_no_note():
    described = describe_subjects("role")["subjects"]["role"]
    assert "legacyActions" not in described


def test_an_org_only_action_round_trips():
    out = dump_org_permissions([{"subject": "member", "action": ["read", "grant-privileges"]}])
    assert out == [{"subject": "member", "action": ["read", "grant-privileges"]}]


def test_org_conditions_survive_validation():
    out = dump_org_permissions(
        [{"subject": "app-connections", "action": "connect", "conditions": {"connectionId": {"$in": ["c1"]}}}]
    )
    assert out[0]["conditions"] == {"connectionId": {"$in": ["c1"]}}


def test_a_project_subject_is_rejected_for_an_org_role():
    with pytest.raises(PermissionValidationError, match="describe-org-permission-subjects"):
        dump_org_permissions([{"subject": "secrets", "action": "read"}])


def test_a_project_action_on_a_shared_subject_is_rejected_for_an_org_role():
    # app-connections exists in both catalogs, with different action names.
    validate_permissions([{"subject": "app-connections", "action": "read-app-connections"}])
    with pytest.raises(PermissionValidationError):
        dump_org_permissions([{"subject": "app-connections", "action": "read-app-connections"}])


def test_describe_org_subjects_returns_the_org_catalog():
    described = describe_org_subjects()
    assert len(described["subjects"]) == 34
    assert "secrets" not in described["subjects"]
    assert "legacyActions" not in described["subjects"]["member"]


def test_describe_org_subjects_rejects_a_project_subject():
    with pytest.raises(PermissionValidationError):
        describe_org_subjects("secrets")


def test_org_and_project_model_names_do_not_collide():
    from infisical_mcp.permissions import _ADAPTER, _ORG_ADAPTER

    assert not set(_ADAPTER.json_schema()["$defs"]) & set(_ORG_ADAPTER.json_schema()["$defs"])
