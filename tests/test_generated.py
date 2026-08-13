import json
from pathlib import Path

from infisical_mcp._generated.permission_catalog import PERMISSION_SUBJECTS

CONTRACT = Path(__file__).resolve().parents[1] / "src/infisical_mcp/_generated/api_contract.json"


def test_catalog_covers_every_subject():
    assert len(PERMISSION_SUBJECTS) == 59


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


def test_contract_contains_the_role_endpoints():
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    create = contract["/api/v1/projects/{projectId}/roles"]["post"]
    assert set(create["body"]) >= {"slug", "name", "permissions"}
    assert create["path"] == ["projectId"]
    assert "patch" in contract["/api/v1/projects/{projectId}/roles/{roleId}"]


def test_contract_is_large_enough_to_be_the_real_spec():
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    assert len(contract) > 1000


def test_sync_destinations_are_collected():
    from infisical_mcp._generated.permission_catalog import SYNC_DESTINATIONS

    assert "github" in SYNC_DESTINATIONS
    assert "aws-parameter-store" in SYNC_DESTINATIONS
    assert "options" not in SYNC_DESTINATIONS
    assert len(SYNC_DESTINATIONS) >= 45
