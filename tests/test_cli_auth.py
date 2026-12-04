"""The `infisical-cli` auth method: user session tokens taken from the Infisical CLI."""

import asyncio
import base64
import json
import time

import httpx
import pytest
import respx

from infisical_mcp import client as client_module
from infisical_mcp.client import InfisicalClient, InfisicalError, fetch_cli_session_token
from infisical_mcp.config import Config, ConfigError

HOST = "https://app.infisical.com"


def make_jwt(exp: float | None, marker: str = "a") -> str:
    def part(obj):
        return base64.urlsafe_b64encode(json.dumps(obj).encode()).rstrip(b"=").decode()

    claims = {"authTokenType": "accessToken", "marker": marker}
    if exp is not None:
        claims["exp"] = int(exp)
    return f"{part({'alg': 'HS256'})}.{part(claims)}.dummysig{marker}"


FRESH = make_jwt(time.time() + 3600, "fresh")
NEWER = make_jwt(time.time() + 7200, "newer")


def cli_config(**overrides):
    env = {"INFISICAL_AUTH_METHOD": "infisical-cli"}
    env.update(overrides)
    return Config.from_env(env)


class FakeProcess:
    def __init__(self, returncode: int, stdout: bytes, hang: bool = False) -> None:
        self.returncode = returncode
        self._stdout = stdout
        self._hang = hang
        self.killed = False

    async def communicate(self):
        if self._hang:
            await asyncio.sleep(3600)
        return self._stdout, b""

    def kill(self):
        self.killed = True
        self.returncode = -9

    async def wait(self):
        return self.returncode


class FakeCli:
    """Stands in for asyncio.create_subprocess_exec and records every call."""

    def __init__(self, status_code: int = 0, tokens=(FRESH,), token_code: int = 0, hang: bool = False):
        self.status_code = status_code
        self.tokens = list(tokens)
        self.token_code = token_code
        self.hang = hang
        self.calls: list[tuple[list[str], dict]] = []

    async def __call__(self, *argv, **kwargs):
        argv = list(argv)
        self.calls.append((argv, kwargs))
        if self.hang:
            return FakeProcess(0, b"", hang=True)
        if argv[1:3] == ["login", "status"]:
            return FakeProcess(self.status_code, b'{"sessions": []}\n')
        if argv[1:4] == ["user", "get", "token"]:
            token = self.tokens.pop(0) if len(self.tokens) > 1 else self.tokens[0]
            return FakeProcess(self.token_code, f"{token}\n".encode())
        raise AssertionError(f"unexpected CLI call {argv}")

    def token_calls(self):
        return [argv for argv, _ in self.calls if argv[1:4] == ["user", "get", "token"]]


@pytest.fixture
def fake_cli(monkeypatch):
    def install(**kwargs):
        cli = FakeCli(**kwargs)
        monkeypatch.setattr(client_module.asyncio, "create_subprocess_exec", cli)
        return cli

    return install


def test_config_accepts_infisical_cli_without_credentials():
    cfg = cli_config()
    assert cfg.auth_method == "infisical-cli"
    assert cfg.cli_path == "infisical"
    assert cfg.token is None


def test_config_reads_cli_path():
    assert cli_config(INFISICAL_CLI_PATH="/opt/bin/infisical").cli_path == "/opt/bin/infisical"


def test_config_error_lists_infisical_cli():
    with pytest.raises(ConfigError, match="infisical-cli"):
        Config.from_env({"INFISICAL_AUTH_METHOD": "password"})


@respx.mock
async def test_cli_token_is_sent_as_bearer(fake_cli):
    cli = fake_cli()
    route = respx.get(f"{HOST}/api/v1/projects").mock(return_value=httpx.Response(200, json={"projects": []}))
    client = InfisicalClient(cli_config())

    assert await client.request("GET", "/api/v1/projects") == {"projects": []}
    assert await client.request("GET", "/api/v1/projects") == {"projects": []}
    await client.aclose()

    assert route.calls[0].request.headers["authorization"] == f"Bearer {FRESH}"
    assert len(cli.token_calls()) == 1, "a valid token is reused, not fetched per request"


async def test_cli_is_run_non_interactively_against_the_configured_host(fake_cli):
    cli = fake_cli()
    await fetch_cli_session_token("infisical", "https://vault.acme.dev")

    status_argv, _ = cli.calls[0]
    token_argv, _ = cli.calls[1]
    assert status_argv[:4] == ["infisical", "login", "status", "--json"]
    assert token_argv[:5] == ["infisical", "user", "get", "token", "--plain"]
    for argv, kwargs in cli.calls:
        assert argv[argv.index("--domain") + 1] == "https://vault.acme.dev"
        assert "--silent" in argv
        assert kwargs["stdin"] == asyncio.subprocess.DEVNULL
        assert kwargs["stdout"] == asyncio.subprocess.PIPE
        assert kwargs["stderr"] == asyncio.subprocess.DEVNULL


async def test_missing_cli_tells_the_user_to_install_and_log_in(monkeypatch):
    async def missing(*argv, **kwargs):
        raise FileNotFoundError(argv[0])

    monkeypatch.setattr(client_module.asyncio, "create_subprocess_exec", missing)
    with pytest.raises(InfisicalError) as info:
        await fetch_cli_session_token("infisical", HOST)
    assert "not found" in info.value.message
    assert "INFISICAL_CLI_PATH" in info.value.message
    assert "infisical login" in info.value.message


async def test_expired_session_never_asks_for_a_token(fake_cli):
    cli = fake_cli(status_code=1)
    with pytest.raises(InfisicalError) as info:
        await fetch_cli_session_token("infisical", HOST)
    assert "infisical login" in info.value.message
    assert info.value.status == 401
    # `user get token` would start an interactive login on an expired session.
    assert cli.token_calls() == []


async def test_failed_token_command_is_reported(fake_cli):
    fake_cli(token_code=1)
    with pytest.raises(InfisicalError, match="infisical login"):
        await fetch_cli_session_token("infisical", HOST)


async def test_unexpected_cli_output_is_not_echoed(fake_cli):
    fake_cli(tokens=("Session ID: abc Token: leaked-value",))
    with pytest.raises(InfisicalError) as info:
        await fetch_cli_session_token("infisical", HOST)
    assert "leaked-value" not in str(info.value)
    assert "leaked-value" not in json.dumps(info.value.as_dict())


async def test_hanging_cli_is_killed(fake_cli, monkeypatch):
    monkeypatch.setattr(client_module, "CLI_TIMEOUT_SECONDS", 0.05)
    fake_cli(hang=True)
    with pytest.raises(InfisicalError, match="did not answer"):
        await fetch_cli_session_token("infisical", HOST)


@respx.mock
async def test_401_fetches_a_new_token_once(fake_cli):
    cli = fake_cli(tokens=(FRESH, NEWER))
    route = respx.get(f"{HOST}/api/v1/projects").mock(
        side_effect=[httpx.Response(401, json={"message": "expired"}), httpx.Response(200, json={"ok": 1})]
    )
    client = InfisicalClient(cli_config())

    assert await client.request("GET", "/api/v1/projects") == {"ok": 1}
    await client.aclose()

    assert [c.request.headers["authorization"] for c in route.calls] == [f"Bearer {FRESH}", f"Bearer {NEWER}"]
    assert len(cli.token_calls()) == 2


@respx.mock
async def test_401_after_refresh_is_returned_without_a_loop(fake_cli):
    cli = fake_cli(tokens=(FRESH, NEWER))
    respx.get(f"{HOST}/api/v1/projects").mock(return_value=httpx.Response(401, json={"message": "nope"}))
    client = InfisicalClient(cli_config())

    with pytest.raises(InfisicalError) as info:
        await client.request("GET", "/api/v1/projects")
    await client.aclose()

    assert info.value.status == 401
    assert len(cli.token_calls()) == 2


@respx.mock
async def test_token_close_to_expiry_is_fetched_again(fake_cli):
    nearly_expired = make_jwt(time.time() + 5, "old")
    cli = fake_cli(tokens=(nearly_expired, NEWER))
    route = respx.get(f"{HOST}/api/v1/projects").mock(return_value=httpx.Response(200, json={}))
    client = InfisicalClient(cli_config())

    await client.request("GET", "/api/v1/projects")
    await client.request("GET", "/api/v1/projects")
    await client.aclose()

    assert route.calls[-1].request.headers["authorization"] == f"Bearer {NEWER}"
    assert len(cli.token_calls()) == 2


@respx.mock
async def test_token_never_appears_in_api_errors(fake_cli):
    fake_cli()
    respx.get(f"{HOST}/api/v1/projects").mock(return_value=httpx.Response(403, json={"message": "forbidden"}))
    client = InfisicalClient(cli_config())

    with pytest.raises(InfisicalError) as info:
        await client.request("GET", "/api/v1/projects")
    await client.aclose()

    rendered = json.dumps(info.value.as_dict()) + str(info.value) + repr(info.value)
    assert FRESH not in rendered
    assert info.value.__context__ is None or FRESH not in repr(info.value.__context__)


@respx.mock
async def test_concurrent_first_requests_fetch_once(fake_cli):
    cli = fake_cli()
    respx.get(f"{HOST}/api/v1/projects").mock(return_value=httpx.Response(200, json={}))
    client = InfisicalClient(cli_config())

    await asyncio.gather(*(client.request("GET", "/api/v1/projects") for _ in range(5)))
    await client.aclose()

    assert len(cli.token_calls()) == 1
