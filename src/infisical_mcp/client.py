"""Authenticated, confined HTTP access to the Infisical REST API."""

from __future__ import annotations

import asyncio
import base64
import binascii
import json as jsonlib
import time
from typing import Any

import httpx

from .config import Config

LOGIN_PATH = "/api/v1/auth/universal-auth/login"
RENEW_PATH = "/api/v1/auth/token/renew"
TIMEOUT_SECONDS = 30.0
CLI_TIMEOUT_SECONDS = 30.0
# Fetch a new CLI session token this long before the current one expires, so a
# request never leaves with a token that dies in flight.
CLI_EXPIRY_SKEW_SECONDS = 60.0


class InfisicalError(Exception):
    """An Infisical API failure, stripped of anything that could leak credentials."""

    def __init__(self, status: int, message: str, request_id: str | None = None) -> None:
        super().__init__(f"Infisical API error {status}: {message}")
        self.status = status
        self.message = message
        self.request_id = request_id

    def as_dict(self) -> dict[str, Any]:
        return {
            "error": {
                "status": self.status,
                "message": self.message,
                "requestId": self.request_id,
            }
        }


def validate_path(path: str) -> None:
    """Confine every request to the configured host's /api namespace.

    Rejects absolute URLs, protocol-relative URLs, traversal segments and any
    path outside /api/. This is the single choke point that keeps the generic
    escape-hatch tool from becoming an SSRF primitive.
    """
    if "://" in path:
        raise ValueError(f"Absolute URLs are not allowed, got {path!r}")
    if path.startswith("//"):
        raise ValueError(f"Protocol-relative paths are not allowed, got {path!r}")
    if not path.startswith("/api/"):
        raise ValueError(f"Path must start with '/api/', got {path!r}")
    if ".." in path.split("/"):
        raise ValueError(f"Path traversal is not allowed, got {path!r}")
    # A traversal segment survives percent-encoding, and httpx forwards the encoded
    # form untouched, so the plain check above would let %2e%2e through.
    if "%2e" in path.lower() or "%2f" in path.lower():
        raise ValueError(f"Percent-encoded path separators or traversal are not allowed, got {path!r}")


def _extract_error(response: httpx.Response) -> InfisicalError:
    """Build an error from a response body without retaining the response itself."""
    message = response.reason_phrase or "request failed"
    request_id = None
    try:
        body = response.json()
    except ValueError:
        body = None
    if isinstance(body, dict):
        raw_message = body.get("message") or body.get("error")
        if isinstance(raw_message, str) and raw_message:
            message = raw_message
        raw_request_id = body.get("requestId")
        if isinstance(raw_request_id, str):
            request_id = raw_request_id
    return InfisicalError(response.status_code, message, request_id)


def _parse_access_token(response: httpx.Response) -> str | None:
    """Pull `accessToken` out of a 2xx login/renew body, without trusting its shape."""
    try:
        body = response.json()
    except ValueError:
        return None
    if not isinstance(body, dict):
        return None
    token = body.get("accessToken")
    return token if isinstance(token, str) and token else None


def _transport_error(exc: httpx.HTTPError) -> InfisicalError:
    """Reduce a transport failure to an error, never touching `exc.request`."""
    return InfisicalError(0, f"transport error: {type(exc).__name__}")


def _jwt_expiry(token: str) -> float | None:
    """Read `exp` from a JWT payload without verifying it; the server does that."""
    parts = token.split(".")
    if len(parts) != 3:
        return None
    payload = parts[1] + "=" * (-len(parts[1]) % 4)
    try:
        claims = jsonlib.loads(base64.urlsafe_b64decode(payload))
    except (binascii.Error, ValueError):
        return None
    exp = claims.get("exp") if isinstance(claims, dict) else None
    return float(exp) if isinstance(exp, int | float) and not isinstance(exp, bool) else None


def _cli_error(message: str, host_url: str) -> InfisicalError:
    return InfisicalError(
        401,
        f"{message}. Run `infisical login --domain {host_url}` and try again.",
    )


async def _run_cli(argv: list[str], host_url: str) -> tuple[int, bytes]:
    """Run the Infisical CLI non-interactively and return (exit code, stdout).

    stdin is closed so the CLI can never wait on a prompt, and stderr is
    discarded: it can carry profile details, and the MCP client reads this
    process's stderr. stdout holds the token, so it is only ever returned to the
    caller, never put into a message.
    """
    try:
        proc = await asyncio.create_subprocess_exec(
            *argv,
            stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
    except FileNotFoundError:
        raise _cli_error(
            f"Infisical CLI not found ({argv[0]!r}); install it or set INFISICAL_CLI_PATH",
            host_url,
        ) from None
    except OSError as exc:
        raise _cli_error(f"Infisical CLI could not be started ({type(exc).__name__})", host_url) from None
    try:
        stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=CLI_TIMEOUT_SECONDS)
    except TimeoutError:
        proc.kill()
        await proc.wait()
        raise _cli_error(
            f"Infisical CLI did not answer within {CLI_TIMEOUT_SECONDS:.0f}s",
            host_url,
        ) from None
    return proc.returncode or 0, stdout


async def fetch_cli_session_token(cli_path: str, host_url: str) -> str:
    """Return the logged-in user's session token from the Infisical CLI.

    `infisical login status` is checked first because `infisical user get token`
    starts an interactive login when the session is missing or expired. The
    explicit `--domain` makes the CLI refuse a session that belongs to another
    instance, so a token is never sent to a host it was not issued for.
    """
    common = ["--domain", host_url, "--silent", "--telemetry=false"]
    code, _ = await _run_cli([cli_path, "login", "status", "--json", *common], host_url)
    if code != 0:
        raise _cli_error(f"No valid Infisical CLI login session for {host_url}", host_url)
    code, stdout = await _run_cli([cli_path, "user", "get", "token", "--plain", *common], host_url)
    if code != 0:
        raise _cli_error("Infisical CLI could not return a session token", host_url)
    token = stdout.decode("utf-8", errors="replace").strip()
    if not token or any(ch.isspace() for ch in token) or token.count(".") != 2:
        raise _cli_error("Infisical CLI returned output that is not a session token", host_url)
    return token


class InfisicalClient:
    def __init__(self, config: Config, http: httpx.AsyncClient | None = None) -> None:
        self._config = config
        self._http = http or httpx.AsyncClient(timeout=TIMEOUT_SECONDS)
        self._token: str | None = config.token if config.auth_method == "access-token" else None
        self._token_expiry: float | None = None
        # Without this, two coroutines racing the first call both see `_token is
        # None` and both POST the login endpoint, burning an extra auth round trip
        # and an extra audit-log entry per race.
        self._auth_lock = asyncio.Lock()

    async def aclose(self) -> None:
        await self._http.aclose()

    def _url(self, path: str) -> str:
        return f"{self._config.host_url}{path}"

    def _token_usable(self) -> bool:
        if self._token is None:
            return False
        if self._token_expiry is None:
            return True
        return time.time() < self._token_expiry - CLI_EXPIRY_SKEW_SECONDS

    async def _ensure_token(self) -> str:
        if self._token_usable():
            return self._token  # type: ignore[return-value]
        async with self._auth_lock:
            # Re-check inside the lock: whoever held it may have logged in already.
            if self._token_usable():
                return self._token  # type: ignore[return-value]
            if self._config.auth_method == "infisical-cli":
                return await self._cli_login()
            return await self._login()

    async def _cli_login(self) -> str:
        token = await fetch_cli_session_token(self._config.cli_path, self._config.host_url)
        self._token = token
        self._token_expiry = _jwt_expiry(token)
        return token

    async def _login(self) -> str:
        # Build the InfisicalError inside the except block, but raise it only
        # after leaving the try/except — raising while still handling `exc`
        # would attach it as __context__, and `exc.request` carries the
        # clientSecret body we're trying not to leak.
        transport_error: InfisicalError | None = None
        try:
            response = await self._http.post(
                self._url(LOGIN_PATH),
                json={
                    "clientId": self._config.client_id,
                    "clientSecret": self._config.client_secret,
                },
            )
        except httpx.HTTPError as exc:
            transport_error = _transport_error(exc)
        if transport_error is not None:
            raise transport_error
        if response.status_code >= 400:
            raise _extract_error(response)
        token = _parse_access_token(response)
        if token is None:
            raise InfisicalError(response.status_code, "malformed login response: missing accessToken")
        self._token = token
        return self._token

    async def _renew_token(self) -> str | None:
        """Renew once. Returns None when renewal is impossible or fails."""
        if self._config.auth_method == "infisical-cli":
            # The CLI may hold a newer session (the user ran `infisical login`
            # again); ask it once. Its errors propagate: they say what to do.
            stale = self._token
            async with self._auth_lock:
                if self._token is not None and self._token != stale:
                    return self._token
                return await self._cli_login()
        if self._config.auth_method != "universal-auth" or self._token is None:
            return None
        try:
            response = await self._http.post(self._url(RENEW_PATH), json={"accessToken": self._token})
        except httpx.HTTPError:
            return None
        if response.status_code >= 400:
            return None
        token = _parse_access_token(response)
        if token is None:
            return None
        self._token = token
        return self._token

    async def request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json: dict[str, Any] | None = None,
    ) -> Any:
        validate_path(path)
        token = await self._ensure_token()
        response = await self._send(method, path, token, params, json)

        if response.status_code == 401:
            renewed = await self._renew_token()
            if renewed is not None:
                response = await self._send(method, path, renewed, params, json)

        if response.status_code >= 400:
            raise _extract_error(response)
        if not response.content:
            return {"ok": True}
        try:
            return response.json()
        except ValueError:
            return {"ok": True, "raw": response.text}

    async def _send(
        self,
        method: str,
        path: str,
        token: str,
        params: dict[str, Any] | None,
        json: dict[str, Any] | None,
    ) -> httpx.Response:
        clean_params = None if params is None else {k: v for k, v in params.items() if v is not None}
        clean_json = None if json is None else {k: v for k, v in json.items() if v is not None}
        # Same __context__ concern as _ensure_token: raise after the except
        # block has exited so `exc` (and its Authorization header) is never
        # attached to the raised InfisicalError.
        transport_error: InfisicalError | None = None
        try:
            response = await self._http.request(
                method,
                self._url(path),
                headers={"Authorization": f"Bearer {token}"},
                params=clean_params,
                json=clean_json,
            )
        except httpx.HTTPError as exc:
            transport_error = _transport_error(exc)
        if transport_error is not None:
            raise transport_error
        return response
