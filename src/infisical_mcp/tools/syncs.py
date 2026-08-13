"""Secret syncs to external destinations, and the app connections they use."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import Field

from .._generated.permission_catalog import SYNC_DESTINATIONS
from ..registry import ToolRegistry

BASE = "/api/v1/secret-syncs"
CONNECTIONS = "/api/v1/app-connections"

Destination = Literal[SYNC_DESTINATIONS]  # type: ignore[valid-type]

_ACTION_PATHS = {
    "sync": "sync-secrets",
    "import": "import-secrets",
    "remove": "remove-secrets",
}

DESTINATION_FIELD = Field(
    description="Sync destination, e.g. 'github', 'aws-parameter-store', 'vercel'."
)


def register(registry: ToolRegistry) -> None:
    client = registry.client
    mode = registry.config.mode

    @registry.tool(
        name="list-sync-options",
        toolset="syncs",
        min_mode="read-only",
        endpoints=(("GET", f"{BASE}/options"),),
    )
    async def list_sync_options() -> dict[str, Any]:
        """List every sync destination with its configuration schema.

        Read this before create-secret-sync: it tells you what
        destinationConfig and syncOptions each destination expects.
        """
        return await client.request("GET", f"{BASE}/options")

    @registry.tool(
        name="list-secret-syncs",
        toolset="syncs",
        min_mode="read-only",
        endpoints=(("GET", f"{BASE}/{{destination}}"),),
    )
    async def list_secret_syncs(
        destination: Annotated[Destination, DESTINATION_FIELD],
        projectId: str,
    ) -> dict[str, Any]:
        """List the configured syncs for one destination."""
        return await client.request(
            "GET", f"{BASE}/{destination}", params={"projectId": projectId}
        )

    @registry.tool(
        name="get-secret-sync",
        toolset="syncs",
        min_mode="read-only",
        endpoints=(("GET", f"{BASE}/{{destination}}/{{syncId}}"),),
    )
    async def get_secret_sync(
        destination: Annotated[Destination, DESTINATION_FIELD], syncId: str
    ) -> dict[str, Any]:
        """Get one secret sync with its configuration and last sync status."""
        return await client.request("GET", f"{BASE}/{destination}/{syncId}")

    @registry.tool(
        name="create-secret-sync",
        toolset="syncs",
        min_mode="write",
        endpoints=(("POST", f"{BASE}/{{destination}}"),),
    )
    async def create_secret_sync(
        destination: Annotated[Destination, DESTINATION_FIELD],
        name: str,
        projectId: str,
        connectionId: Annotated[
            str, Field(description="App connection id; see list-app-connections.")
        ],
        environment: str,
        secretPath: str,
        syncOptions: Annotated[
            dict[str, Any],
            Field(description="Destination-specific options; see list-sync-options."),
        ],
        destinationConfig: Annotated[
            dict[str, Any],
            Field(description="Destination-specific target; see list-sync-options."),
        ],
        description: str | None = None,
        isAutoSyncEnabled: Annotated[
            bool | None, Field(description="Re-sync automatically when secrets change.")
        ] = None,
    ) -> dict[str, Any]:
        """Create a secret sync that pushes secrets to an external destination.

        Call list-sync-options first for the destination's required
        destinationConfig and syncOptions shape, and list-app-connections for
        the connectionId.
        """
        return await client.request(
            "POST",
            f"{BASE}/{destination}",
            json={
                "name": name,
                "projectId": projectId,
                "connectionId": connectionId,
                "environment": environment,
                "secretPath": secretPath,
                "syncOptions": syncOptions,
                "destinationConfig": destinationConfig,
                "description": description,
                "isAutoSyncEnabled": isAutoSyncEnabled,
            },
        )

    @registry.tool(
        name="update-secret-sync",
        toolset="syncs",
        min_mode="write",
        endpoints=(("PATCH", f"{BASE}/{{destination}}/{{syncId}}"),),
    )
    async def update_secret_sync(
        destination: Annotated[Destination, DESTINATION_FIELD],
        syncId: str,
        name: str | None = None,
        description: str | None = None,
        connectionId: str | None = None,
        environment: str | None = None,
        secretPath: str | None = None,
        syncOptions: dict[str, Any] | None = None,
        destinationConfig: dict[str, Any] | None = None,
        isAutoSyncEnabled: bool | None = None,
    ) -> dict[str, Any]:
        """Update a secret sync. Only supplied fields change."""
        return await client.request(
            "PATCH",
            f"{BASE}/{destination}/{syncId}",
            json={
                "name": name,
                "description": description,
                "connectionId": connectionId,
                "environment": environment,
                "secretPath": secretPath,
                "syncOptions": syncOptions,
                "destinationConfig": destinationConfig,
                "isAutoSyncEnabled": isAutoSyncEnabled,
            },
        )

    @registry.tool(
        name="delete-secret-sync",
        toolset="syncs",
        min_mode="admin",
        endpoints=(("DELETE", f"{BASE}/{{destination}}/{{syncId}}"),),
    )
    async def delete_secret_sync(
        destination: Annotated[Destination, DESTINATION_FIELD], syncId: str
    ) -> dict[str, Any]:
        """Delete a secret sync. Secrets already pushed to the destination stay there."""
        return await client.request("DELETE", f"{BASE}/{destination}/{syncId}")

    @registry.tool(
        name="trigger-secret-sync",
        toolset="syncs",
        min_mode="write",
        endpoints=(
            ("POST", f"{BASE}/{{destination}}/{{syncId}}/sync-secrets"),
            ("POST", f"{BASE}/{{destination}}/{{syncId}}/import-secrets"),
            ("POST", f"{BASE}/{{destination}}/{{syncId}}/remove-secrets"),
        ),
    )
    async def trigger_secret_sync(
        destination: Annotated[Destination, DESTINATION_FIELD],
        syncId: str,
        action: Annotated[
            Literal["sync", "import", "remove"],
            Field(
                description=(
                    "sync pushes Infisical's secrets to the destination; "
                    "import pulls the destination's secrets into Infisical; "
                    "remove DELETES the synced secrets at the destination."
                )
            ),
        ] = "sync",
    ) -> dict[str, Any]:
        """Run a secret sync now.

        action='remove' deletes secrets at the destination, not in Infisical.
        """
        if action == "remove" and mode != "admin":
            raise ValueError(
                "action='remove' deletes the synced secrets at the destination and "
                "requires INFISICAL_MCP_MODE=admin. Use 'sync' or 'import' otherwise."
            )
        return await client.request(
            "POST", f"{BASE}/{destination}/{syncId}/{_ACTION_PATHS[action]}"
        )

    @registry.tool(
        name="list-app-connections",
        toolset="syncs",
        min_mode="read-only",
        endpoints=(("GET", CONNECTIONS),),
    )
    async def list_app_connections() -> dict[str, Any]:
        """List the configured app connections, with the ids secret syncs need."""
        return await client.request("GET", CONNECTIONS)

    @registry.tool(
        name="list-app-connection-options",
        toolset="syncs",
        min_mode="read-only",
        endpoints=(("GET", f"{CONNECTIONS}/options"),),
    )
    async def list_app_connection_options() -> dict[str, Any]:
        """List every app connection type Infisical supports and what each needs."""
        return await client.request("GET", f"{CONNECTIONS}/options")
