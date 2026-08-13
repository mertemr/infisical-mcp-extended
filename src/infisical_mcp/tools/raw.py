"""Generic access to Infisical endpoints that have no first-class tool."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import Field

from ..registry import ToolRegistry

METHODS = ("GET", "POST", "PATCH", "PUT", "DELETE")
READ_METHODS = frozenset({"GET"})


def register(registry: ToolRegistry) -> None:
    client = registry.client
    mode = registry.config.mode

    @registry.tool(
        name="infisical-api-request",
        toolset="core",
        min_mode="read-only",
    )
    async def infisical_api_request(
        path: Annotated[
            str,
            Field(
                description=(
                    "Endpoint path beginning with /api/, e.g. "
                    "'/api/v1/organization/roles'. Not a full URL — the host "
                    "comes from INFISICAL_HOST_URL."
                )
            ),
        ],
        method: Annotated[
            Literal["GET", "POST", "PATCH", "PUT", "DELETE"],
            Field(description="HTTP method."),
        ] = "GET",
        params: Annotated[
            dict[str, Any] | None, Field(description="Query string parameters.")
        ] = None,
        body: Annotated[dict[str, Any] | None, Field(description="JSON request body.")] = None,
    ) -> dict[str, Any]:
        """Call any Infisical API endpoint directly.

        Use this only for endpoints with no dedicated tool — webhooks,
        approval policies, KMS, PKI and the rest of the long tail. Prefer the
        dedicated tools where they exist; they validate input and this does not.

        The path is confined to the configured Infisical host's /api namespace.
        """
        upper = method.upper()
        if upper not in METHODS:
            raise ValueError(f"Unsupported method {method!r}. Use one of: {', '.join(METHODS)}")
        if mode == "read-only" and upper not in READ_METHODS:
            raise ValueError(
                f"Server is in read-only mode; {upper} is not permitted. "
                "Set INFISICAL_MCP_MODE=write or admin to allow mutations."
            )
        return await client.request(upper, path, params=params, json=body)
