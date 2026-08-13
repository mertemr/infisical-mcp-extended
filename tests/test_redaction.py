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
