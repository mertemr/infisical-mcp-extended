from infisical_mcp.redaction import redact


def test_disabled_redaction_returns_the_payload_untouched():
    payload = {"secrets": [{"secretKey": "DB", "secretValue": "hunter2"}]}
    assert redact(payload, enabled=False) == payload


def test_secret_values_are_masked_at_any_depth():
    payload = {
        "secrets": [{"secretKey": "DB", "secretValue": "hunter2"}],
        "imports": [{"secrets": [{"secretKey": "API", "secretValue": "sk-live"}]}],
    }
    out = redact(payload, enabled=True)
    assert out["secrets"][0]["secretValue"] == "[REDACTED]"
    assert out["imports"][0]["secrets"][0]["secretValue"] == "[REDACTED]"


def test_metadata_survives_redaction():
    payload = {"secret": {"secretKey": "DB", "secretValue": "x", "secretPath": "/app"}}
    out = redact(payload, enabled=True)
    assert out["secret"]["secretKey"] == "DB"
    assert out["secret"]["secretPath"] == "/app"


def test_redaction_does_not_mutate_the_input():
    payload = {"secret": {"secretValue": "hunter2"}}
    redact(payload, enabled=True)
    assert payload["secret"]["secretValue"] == "hunter2"


def test_lease_credentials_in_an_untyped_container_are_masked():
    """A lease's credentials arrive under `data`/`config`, not under secretValue."""
    from infisical_mcp.redaction import LEASE_CREDENTIAL_KEYS, SECRET_VALUE_KEYS

    payload = {
        "lease": {"id": "l1", "expireAt": "2026-01-01", "config": {"schema": "public"}},
        "data": {"DB_USERNAME": "svc", "DB_PASSWORD": "hunter2"},
    }
    out = redact(payload, True, SECRET_VALUE_KEYS | LEASE_CREDENTIAL_KEYS)

    assert out["data"] == "[REDACTED]"
    assert out["lease"]["config"] == "[REDACTED]"
    assert out["lease"]["id"] == "l1", "non-credential lease metadata must survive"
    assert out["lease"]["expireAt"] == "2026-01-01"


def test_a_secret_read_does_not_mask_unrelated_data_keys():
    """`data` is a generic key, so the widened set is scoped to leases only."""
    payload = {"secrets": [{"secretKey": "K", "secretValue": "v"}], "data": {"page": 1}}
    out = redact(payload, True)

    assert out["secrets"][0]["secretValue"] == "[REDACTED]"
    assert out["data"] == {"page": 1}
