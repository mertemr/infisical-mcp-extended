import pytest

from infisical_mcp.config import Config, ConfigError


def base_env(**overrides):
    env = {
        "INFISICAL_AUTH_METHOD": "access-token",
        "INFISICAL_TOKEN": "st.abc",
    }
    env.update(overrides)
    return env


def test_defaults():
    cfg = Config.from_env(base_env())
    assert cfg.host_url == "https://app.infisical.com"
    assert cfg.mode == "write"
    assert cfg.toolsets == frozenset({"core", "secrets"})
    assert cfg.redact_secret_values is False


def test_host_url_is_normalised():
    cfg = Config.from_env(base_env(INFISICAL_HOST_URL="https://vault.acme.dev/api/"))
    assert cfg.host_url == "https://vault.acme.dev"


def test_token_auth_requires_token():
    with pytest.raises(ConfigError, match="INFISICAL_TOKEN"):
        Config.from_env({"INFISICAL_AUTH_METHOD": "access-token"})


def test_universal_auth_requires_client_id_and_secret():
    with pytest.raises(ConfigError, match="INFISICAL_UNIVERSAL_AUTH_CLIENT_ID"):
        Config.from_env({"INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET": "s"})


def test_universal_auth_is_the_default_method():
    cfg = Config.from_env(
        {
            "INFISICAL_UNIVERSAL_AUTH_CLIENT_ID": "id",
            "INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET": "secret",
        }
    )
    assert cfg.auth_method == "universal-auth"


def test_unknown_auth_method_is_rejected():
    with pytest.raises(ConfigError, match="INFISICAL_AUTH_METHOD"):
        Config.from_env({"INFISICAL_AUTH_METHOD": "carrier-pigeon"})


def test_unknown_toolset_is_rejected():
    with pytest.raises(ConfigError, match="wombats"):
        Config.from_env(base_env(INFISICAL_MCP_TOOLSETS="core,wombats"))


def test_all_separator_toolsets_are_rejected_not_silently_emptied():
    with pytest.raises(ConfigError, match="INFISICAL_MCP_TOOLSETS"):
        Config.from_env(base_env(INFISICAL_MCP_TOOLSETS=" , , "))


def test_toolsets_are_trimmed_and_deduped():
    cfg = Config.from_env(base_env(INFISICAL_MCP_TOOLSETS=" core , secrets ,core "))
    assert cfg.toolsets == frozenset({"core", "secrets"})


def test_unknown_mode_is_rejected():
    with pytest.raises(ConfigError, match="INFISICAL_MCP_MODE"):
        Config.from_env(base_env(INFISICAL_MCP_MODE="god"))


@pytest.mark.parametrize(
    "raw,expected",
    [("true", True), ("TRUE", True), ("1", True), ("false", False), ("", False)],
)
def test_redaction_flag_parsing(raw, expected):
    cfg = Config.from_env(base_env(INFISICAL_REDACT_SECRET_VALUES=raw))
    assert cfg.redact_secret_values is expected


def test_is_enabled_requires_both_toolset_and_mode():
    cfg = Config.from_env(
        base_env(INFISICAL_MCP_MODE="write", INFISICAL_MCP_TOOLSETS="core")
    )
    assert cfg.is_enabled("core", "read-only") is True
    assert cfg.is_enabled("core", "write") is True
    assert cfg.is_enabled("core", "admin") is False
    assert cfg.is_enabled("syncs", "read-only") is False


def test_admin_mode_enables_every_min_mode():
    cfg = Config.from_env(base_env(INFISICAL_MCP_MODE="admin"))
    assert cfg.is_enabled("core", "admin") is True
