import json
from pathlib import Path

from infisical_mcp._generated.permission_catalog import (
    DEPRECATED_SUBJECTS,
    PERMISSION_SUBJECTS,
)

CONTRACT = Path(__file__).resolve().parents[1] / "src/infisical_mcp/_generated/api_contract.json"


def test_catalog_covers_every_subject():
    assert len(PERMISSION_SUBJECTS) == 59


def test_org_catalog_is_collected_separately():
    from infisical_mcp._generated.permission_catalog import ORG_PERMISSION_SUBJECTS

    assert len(ORG_PERMISSION_SUBJECTS) == 34
    assert ORG_PERMISSION_SUBJECTS["role"].actions == ("read", "create", "edit", "delete")
    for subject, spec in ORG_PERMISSION_SUBJECTS.items():
        assert spec.actions, f"org {subject} has no actions"


def test_secrets_subject_matches_the_published_spec():
    spec = PERMISSION_SUBJECTS["secrets"]
    assert spec.actions == (
        "read",
        "describeSecret",
        "readValue",
        "create",
        "edit",
        "delete",
    )
    assert spec.conditions["environment"] == ("$eq", "$ne", "$in", "$glob")
    assert spec.conditions["secretTags"] == ("$in", "$all")
    assert spec.inverted is True


def test_role_subject_supports_neither_conditions_nor_inversion():
    spec = PERMISSION_SUBJECTS["role"]
    assert spec.actions == ("read", "create", "edit", "delete")
    assert spec.conditions == {}
    assert spec.inverted is False


def test_deprecated_subjects_are_excluded_from_the_catalog():
    assert len(DEPRECATED_SUBJECTS) == 8
    assert "ssh-hosts" in DEPRECATED_SUBJECTS
    assert "ssh-hosts" not in PERMISSION_SUBJECTS


def test_every_subject_has_at_least_one_action():
    for subject, spec in PERMISSION_SUBJECTS.items():
        assert spec.actions, f"{subject} has no actions"


def test_every_condition_key_has_at_least_one_operator():
    for subject, spec in PERMISSION_SUBJECTS.items():
        for key, operators in spec.conditions.items():
            assert operators, f"{subject}.{key} has no operators"


def test_contract_contains_the_role_endpoints():
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    create = contract["/api/v1/projects/{projectId}/roles"]["post"]
    assert set(create["body"]) >= {"slug", "name", "permissions"}
    assert create["path"] == ["projectId"]
    assert "patch" in contract["/api/v1/projects/{projectId}/roles/{roleId}"]


def test_contract_collects_required_fields_nested_in_allof():
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    create = contract["/api/v1/app-connections/github"]["post"]
    assert "name" in create["body"]


def test_contract_is_large_enough_to_be_the_real_spec():
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    assert len(contract) > 1000


def test_sync_destinations_are_collected():
    from infisical_mcp._generated.permission_catalog import SYNC_DESTINATIONS

    assert "github" in SYNC_DESTINATIONS
    assert "aws-parameter-store" in SYNC_DESTINATIONS
    assert "options" not in SYNC_DESTINATIONS
    assert len(SYNC_DESTINATIONS) >= 45


def test_rotation_types_are_collected():
    from infisical_mcp._generated.permission_catalog import ROTATION_TYPES

    assert "postgres-credentials" in ROTATION_TYPES
    assert "options" not in ROTATION_TYPES
    assert len(ROTATION_TYPES) >= 25
