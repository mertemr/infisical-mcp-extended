import asyncio
import httpx
import pytest
import respx

from infisical_mcp.client import InfisicalClient, InfisicalError, validate_path
from infisical_mcp.config import Config

HOST = "https://app.infisical.com"


def token_config(**overrides):
    env = {"INFISICAL_AUTH_METHOD": "access-token", "INFISICAL_TOKEN": "st.abc"}
    env.update(overrides)
    return Config.from_env(env)


def universal_config():
    return Config.from_env(
        {
            "INFISICAL_UNIVERSAL_AUTH_CLIENT_ID": "cid",
            "INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET": "csecret",
        }
    )


@pytest.mark.parametrize(
    "bad",
    [
        "/v1/projects",
        "api/v1/projects",
        "/api/../../etc/passwd",
        "/api/v1/../../secret",
        "https://evil.example.com/api/v1/projects",
        "//evil.example.com/api/v1/projects",
    ],
)
def test_validate_path_rejects_unsafe_paths(bad):
    with pytest.raises(ValueError):
        validate_path(bad)


def test_validate_path_accepts_api_paths():
    validate_path("/api/v1/projects")
    validate_path("/api/v4/secrets/DB_URL")


@respx.mock
async def test_token_auth_sends_bearer_header():
    route = respx.get(f"{HOST}/api/v1/projects").mock(
        return_value=httpx.Response(200, json={"projects": []})
    )
    client = InfisicalClient(token_config())
    result = await client.request("GET", "/api/v1/projects")
    await client.aclose()

    assert result == {"projects": []}
    assert route.calls[0].request.headers["authorization"] == "Bearer st.abc"


@respx.mock
async def test_universal_auth_logs_in_once_and_reuses_the_token():
    login = respx.post(f"{HOST}/api/v1/auth/universal-auth/login").mock(
        return_value=httpx.Response(200, json={"accessToken": "st.fresh"})
    )
    listing = respx.get(f"{HOST}/api/v1/projects").mock(
        return_value=httpx.Response(200, json={"projects": []})
    )
    client = InfisicalClient(universal_config())
    await client.request("GET", "/api/v1/projects")
    await client.request("GET", "/api/v1/projects")
    await client.aclose()

    assert login.call_count == 1
    assert listing.calls[1].request.headers["authorization"] == "Bearer st.fresh"


@respx.mock
async def test_a_401_triggers_exactly_one_renewal_then_retries():
    respx.post(f"{HOST}/api/v1/auth/universal-auth/login").mock(
        return_value=httpx.Response(200, json={"accessToken": "st.old"})
    )
    renew = respx.post(f"{HOST}/api/v1/auth/token/renew").mock(
        return_value=httpx.Response(200, json={"accessToken": "st.new"})
    )
    listing = respx.get(f"{HOST}/api/v1/projects").mock(
        side_effect=[
            httpx.Response(401, json={"message": "expired"}),
            httpx.Response(200, json={"projects": ["p"]}),
        ]
    )
    client = InfisicalClient(universal_config())
    result = await client.request("GET", "/api/v1/projects")
    await client.aclose()

    assert result == {"projects": ["p"]}
    assert renew.call_count == 1
    assert listing.call_count == 2
    assert listing.calls[1].request.headers["authorization"] == "Bearer st.new"


@respx.mock
async def test_a_second_401_surfaces_as_an_error_without_looping():
    respx.post(f"{HOST}/api/v1/auth/universal-auth/login").mock(
        return_value=httpx.Response(200, json={"accessToken": "st.old"})
    )
    renew = respx.post(f"{HOST}/api/v1/auth/token/renew").mock(
        return_value=httpx.Response(200, json={"accessToken": "st.new"})
    )
    listing = respx.get(f"{HOST}/api/v1/projects").mock(
        return_value=httpx.Response(401, json={"message": "still expired"})
    )
    client = InfisicalClient(universal_config())
    with pytest.raises(InfisicalError) as excinfo:
        await client.request("GET", "/api/v1/projects")
    await client.aclose()

    assert excinfo.value.status == 401
    assert renew.call_count == 1
    assert listing.call_count == 2


@respx.mock
async def test_errors_carry_status_message_and_request_id_only():
    respx.get(f"{HOST}/api/v1/projects/p1").mock(
        return_value=httpx.Response(
            403, json={"message": "forbidden", "requestId": "req-42", "statusCode": 403}
        )
    )
    client = InfisicalClient(token_config())
    with pytest.raises(InfisicalError) as excinfo:
        await client.request("GET", "/api/v1/projects/p1")
    await client.aclose()

    assert excinfo.value.as_dict() == {
        "error": {"status": 403, "message": "forbidden", "requestId": "req-42"}
    }


@respx.mock
async def test_error_text_never_contains_the_bearer_token():
    respx.get(f"{HOST}/api/v1/projects").mock(
        return_value=httpx.Response(500, text="upstream exploded")
    )
    client = InfisicalClient(token_config())
    with pytest.raises(InfisicalError) as excinfo:
        await client.request("GET", "/api/v1/projects")
    await client.aclose()

    rendered = str(excinfo.value) + repr(excinfo.value.as_dict())
    assert "st.abc" not in rendered
    assert "Bearer" not in rendered


@respx.mock
async def test_custom_host_url_is_honoured():
    respx.get("https://vault.acme.dev/api/v1/projects").mock(
        return_value=httpx.Response(200, json={"projects": []})
    )
    client = InfisicalClient(
        token_config(INFISICAL_HOST_URL="https://vault.acme.dev/api")
    )
    assert await client.request("GET", "/api/v1/projects") == {"projects": []}
    await client.aclose()


@respx.mock
async def test_none_valued_params_and_body_fields_are_dropped():
    route = respx.post(f"{HOST}/api/v4/secrets/DB_URL").mock(
        return_value=httpx.Response(200, json={"secret": {}})
    )
    client = InfisicalClient(token_config())
    await client.request(
        "POST",
        "/api/v4/secrets/DB_URL",
        params={"keep": "yes", "drop": None},
        json={"projectId": "p1", "secretComment": None},
    )
    await client.aclose()

    request = route.calls[0].request
    assert b'"secretComment"' not in request.content
    assert "drop" not in request.url.query.decode()


@respx.mock
async def test_a_login_response_missing_access_token_surfaces_as_an_error():
    respx.post(f"{HOST}/api/v1/auth/universal-auth/login").mock(
        return_value=httpx.Response(200, json={"message": "ok"})
    )
    client = InfisicalClient(universal_config())
    with pytest.raises(InfisicalError) as excinfo:
        await client.request("GET", "/api/v1/projects")
    await client.aclose()

    rendered = str(excinfo.value) + repr(excinfo.value.as_dict())
    assert "csecret" not in rendered


@respx.mock
async def test_a_transport_failure_surfaces_as_an_error_without_leaking_the_request():
    respx.get(f"{HOST}/api/v1/projects").mock(side_effect=httpx.ConnectError("boom"))
    client = InfisicalClient(token_config())
    with pytest.raises(InfisicalError) as excinfo:
        await client.request("GET", "/api/v1/projects")
    await client.aclose()

    assert excinfo.value.status == 0
    rendered = str(excinfo.value) + repr(excinfo.value.as_dict())
    assert "st.abc" not in rendered
    assert "Bearer" not in rendered
    # The original httpx.HTTPError (and its .request, which carries the
    # Authorization header) must not be reachable via exception chaining.
    assert excinfo.value.__cause__ is None
    assert excinfo.value.__context__ is None


@respx.mock
async def test_a_transport_failure_during_renewal_surfaces_the_original_401():
    respx.post(f"{HOST}/api/v1/auth/universal-auth/login").mock(
        return_value=httpx.Response(200, json={"accessToken": "st.old"})
    )
    renew = respx.post(f"{HOST}/api/v1/auth/token/renew").mock(
        side_effect=httpx.ConnectError("boom")
    )
    listing = respx.get(f"{HOST}/api/v1/projects").mock(
        return_value=httpx.Response(401, json={"message": "expired"})
    )
    client = InfisicalClient(universal_config())
    with pytest.raises(InfisicalError) as excinfo:
        await client.request("GET", "/api/v1/projects")
    await client.aclose()

    assert excinfo.value.status == 401
    assert renew.call_count == 1
    # Renewal itself failed, so no retry is attempted against the listing
    # endpoint: one send, one renewal attempt, no third HTTP call.
    assert listing.call_count == 1


@respx.mock
async def test_a_renewal_response_missing_access_token_surfaces_the_original_401():
    respx.post(f"{HOST}/api/v1/auth/universal-auth/login").mock(
        return_value=httpx.Response(200, json={"accessToken": "st.old"})
    )
    renew = respx.post(f"{HOST}/api/v1/auth/token/renew").mock(
        return_value=httpx.Response(200, json={"message": "ok"})
    )
    listing = respx.get(f"{HOST}/api/v1/projects").mock(
        return_value=httpx.Response(401, json={"message": "expired"})
    )
    client = InfisicalClient(universal_config())
    with pytest.raises(InfisicalError) as excinfo:
        await client.request("GET", "/api/v1/projects")
    await client.aclose()

    assert excinfo.value.status == 401
    assert renew.call_count == 1
    assert listing.call_count == 1


@pytest.mark.parametrize(
    "encoded",
    ["/api/v1/%2e%2e/etc/passwd", "/api/v1/projects/%2E%2E/secret", "/api/v1%2fadmin"],
)
def test_validate_path_rejects_percent_encoded_traversal(encoded):
    """httpx forwards the encoded form untouched, so the plain '..' check misses it."""
    with pytest.raises(ValueError):
        validate_path(encoded)


@respx.mock
async def test_concurrent_first_calls_log_in_only_once():
    login = respx.post(f"{HOST}/api/v1/auth/universal-auth/login").mock(
        return_value=httpx.Response(200, json={"accessToken": "st.fresh"})
    )
    respx.get(f"{HOST}/api/v1/projects").mock(
        return_value=httpx.Response(200, json={"projects": []})
    )
    client = InfisicalClient(universal_config())
    await asyncio.gather(*(client.request("GET", "/api/v1/projects") for _ in range(5)))
    await client.aclose()

    assert login.call_count == 1
