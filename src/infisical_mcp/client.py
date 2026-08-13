"""Authenticated, confined HTTP access to the Infisical REST API."""

from __future__ import annotations

import asyncio
from typing import Any

import httpx

from .config import Config

LOGIN_PATH = "/api/v1/auth/universal-auth/login"
RENEW_PATH = "/api/v1/auth/token/renew"
TIMEOUT_SECONDS = 30.0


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
        raise ValueError(
            f"Percent-encoded path separators or traversal are not allowed, got {path!r}"
        )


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


class InfisicalClient:
    def __init__(self, config: Config, http: httpx.AsyncClient | None = None) -> None:
        self._config = config
        self._http = http or httpx.AsyncClient(timeout=TIMEOUT_SECONDS)
        self._token: str | None = (
            config.token if config.auth_method == "access-token" else None
        )
        # Without this, two coroutines racing the first call both see `_token is
        # None` and both POST the login endpoint, burning an extra auth round trip
        # and an extra audit-log entry per race.
        self._auth_lock = asyncio.Lock()

    async def aclose(self) -> None:
        await self._http.aclose()

    def _url(self, path: str) -> str:
        return f"{self._config.host_url}{path}"

    async def _ensure_token(self) -> str:
        if self._token is not None:
            return self._token
        async with self._auth_lock:
            # Re-check inside the lock: whoever held it may have logged in already.
            if self._token is not None:
                return self._token
            return await self._login()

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
            raise InfisicalError(
                response.status_code, "malformed login response: missing accessToken"
            )
        self._token = token
        return self._token

    async def _renew_token(self) -> str | None:
        """Renew once. Returns None when renewal is impossible or fails."""
        if self._config.auth_method != "universal-auth" or self._token is None:
            return None
        try:
            response = await self._http.post(
                self._url(RENEW_PATH), json={"accessToken": self._token}
            )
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
        clean_params = (
            None if params is None else {k: v for k, v in params.items() if v is not None}
        )
        clean_json = (
            None if json is None else {k: v for k, v in json.items() if v is not None}
        )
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
