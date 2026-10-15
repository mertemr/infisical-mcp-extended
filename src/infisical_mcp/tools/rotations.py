"""Secret rotations, routed per rotation type."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import Field

from .._generated.permission_catalog import ROTATION_TYPES
from ..redaction import redact
from ..registry import ToolRegistry

BASE = "/api/v2/secret-rotations"

RotationType = Literal[ROTATION_TYPES]  # type: ignore[valid-type]

ROTATION_TYPE_FIELD = Field(
    description="Rotation type, e.g. 'postgres-credentials', 'aws-iam-user-secret'; see list-secret-rotation-options."
)

# Generated credentials are provider-specific (username/password, an access key
# pair, a private key, ...), so the whole container is masked rather than a key.
GENERATED_CREDENTIAL_KEYS = frozenset({"generatedCredentials"})


def register(registry: ToolRegistry) -> None:
    client = registry.client
    should_redact = registry.config.redact_secret_values

    @registry.tool(
        name="list-secret-rotation-options",
        toolset="secrets",
        min_mode="read-only",
        endpoints=(("GET", f"{BASE}/options"),),
    )
    async def list_secret_rotation_options() -> dict[str, Any]:
        """List every rotation type with the app connection it needs and a template
        of its parameters and secretsMapping.

        Read this before create-secret-rotation.
        """
        return await client.request("GET", f"{BASE}/options")

    @registry.tool(
        name="list-secret-rotations",
        toolset="secrets",
        min_mode="read-only",
        endpoints=(("GET", BASE),),
    )
    async def list_secret_rotations(projectId: str) -> dict[str, Any]:
        """List the configured secret rotations in a project, of every type.

        Each entry's `type` and `id` are the rotationType and rotationId the other
        rotation tools take. Unlike the dynamic-secret tools, this one takes the project id.
        """
        return await client.request("GET", BASE, params={"projectId": projectId})

    @registry.tool(
        name="list-secret-rotations-by-type",
        toolset="secrets",
        min_mode="read-only",
        endpoints=(("GET", f"{BASE}/{{rotationType}}"),),
    )
    async def list_secret_rotations_by_type(
        rotationType: Annotated[RotationType, ROTATION_TYPE_FIELD],
        projectId: str,
    ) -> dict[str, Any]:
        """List a project's secret rotations of one type. list-secret-rotations covers every type."""
        return await client.request("GET", f"{BASE}/{rotationType}", params={"projectId": projectId})

    @registry.tool(
        name="get-secret-rotation",
        toolset="secrets",
        min_mode="read-only",
        endpoints=(("GET", f"{BASE}/{{rotationType}}/{{rotationId}}"),),
    )
    async def get_secret_rotation(
        rotationType: Annotated[RotationType, ROTATION_TYPE_FIELD],
        rotationId: str,
    ) -> dict[str, Any]:
        """Get one secret rotation with its schedule and last rotation status.

        list-secret-rotations gives each rotation's rotationType (`type`) and rotationId (`id`).
        """
        return await client.request("GET", f"{BASE}/{rotationType}/{rotationId}")

    @registry.tool(
        name="get-secret-rotation-by-name",
        toolset="secrets",
        min_mode="read-only",
        endpoints=(("GET", f"{BASE}/{{rotationType}}/rotation-name/{{rotationName}}"),),
    )
    async def get_secret_rotation_by_name(
        rotationType: Annotated[RotationType, ROTATION_TYPE_FIELD],
        rotationName: str,
        projectId: str,
        environment: Annotated[str, Field(description="Environment slug.")],
        secretPath: str = "/",
    ) -> dict[str, Any]:
        """Get one secret rotation by its name and location."""
        return await client.request(
            "GET",
            f"{BASE}/{rotationType}/rotation-name/{rotationName}",
            params={"projectId": projectId, "environment": environment, "secretPath": secretPath},
        )

    @registry.tool(
        name="create-secret-rotation",
        toolset="secrets",
        min_mode="write",
        endpoints=(("POST", f"{BASE}/{{rotationType}}"),),
    )
    async def create_secret_rotation(
        rotationType: Annotated[RotationType, ROTATION_TYPE_FIELD],
        name: str,
        projectId: str,
        connectionId: Annotated[str, Field(description="App connection id; see list-app-connections.")],
        environment: Annotated[str, Field(description="Environment slug.")],
        secretPath: str,
        rotationInterval: Annotated[int, Field(description="Days between automatic rotations.")],
        parameters: Annotated[
            dict[str, Any],
            Field(description="Provider-specific rotation target; see list-secret-rotation-options."),
        ],
        secretsMapping: Annotated[
            dict[str, str],
            Field(description="Which secret names receive the rotated values; see list-secret-rotation-options."),
        ],
        description: str | None = None,
        isAutoRotationEnabled: bool | None = None,
        rotateAtUtc: Annotated[
            dict[str, int] | None,
            Field(description="{'hours': 0-23, 'minutes': 0-59}. Defaults to 00:00 UTC."),
        ] = None,
        temporaryParameters: Annotated[
            dict[str, Any] | None,
            Field(
                description=(
                    "Only for ldap-password and the *-local-account types, e.g. "
                    "{'password': <current password>} when rotating as the target user."
                )
            ),
        ] = None,
    ) -> dict[str, Any]:
        """Create a secret rotation that periodically regenerates credentials at a
        provider and writes them into project secrets.

        Call list-secret-rotation-options first for the type's parameters and
        secretsMapping shape, and list-app-connections for the connectionId.
        """
        return await client.request(
            "POST",
            f"{BASE}/{rotationType}",
            json={
                "name": name,
                "projectId": projectId,
                "connectionId": connectionId,
                "environment": environment,
                "secretPath": secretPath,
                "rotationInterval": rotationInterval,
                "parameters": parameters,
                "secretsMapping": secretsMapping,
                "description": description,
                "isAutoRotationEnabled": isAutoRotationEnabled,
                "rotateAtUtc": rotateAtUtc,
                "temporaryParameters": temporaryParameters,
            },
        )

    @registry.tool(
        name="update-secret-rotation",
        toolset="secrets",
        min_mode="write",
        endpoints=(("PATCH", f"{BASE}/{{rotationType}}/{{rotationId}}"),),
    )
    async def update_secret_rotation(
        rotationType: Annotated[RotationType, ROTATION_TYPE_FIELD],
        rotationId: str,
        name: str | None = None,
        description: str | None = None,
        isAutoRotationEnabled: bool | None = None,
        rotationInterval: Annotated[int | None, Field(description="Days between automatic rotations.")] = None,
        rotateAtUtc: Annotated[dict[str, int] | None, Field(description="{'hours': 0-23, 'minutes': 0-59}.")] = None,
        parameters: dict[str, Any] | None = None,
        secretsMapping: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Update a secret rotation. Only supplied fields change.

        parameters and secretsMapping each replace the stored object whole, so
        read the rotation first with get-secret-rotation and resend every field.
        """
        return await client.request(
            "PATCH",
            f"{BASE}/{rotationType}/{rotationId}",
            json={
                "name": name,
                "description": description,
                "isAutoRotationEnabled": isAutoRotationEnabled,
                "rotationInterval": rotationInterval,
                "rotateAtUtc": rotateAtUtc,
                "parameters": parameters,
                "secretsMapping": secretsMapping,
            },
        )

    @registry.tool(
        name="delete-secret-rotation",
        toolset="secrets",
        min_mode="admin",
        endpoints=(("DELETE", f"{BASE}/{{rotationType}}/{{rotationId}}"),),
    )
    async def delete_secret_rotation(
        rotationType: Annotated[RotationType, ROTATION_TYPE_FIELD],
        rotationId: str,
        deleteSecrets: Annotated[
            bool, Field(description="Also delete the project secrets this rotation writes to.")
        ] = False,
        revokeGeneratedCredentials: Annotated[
            bool, Field(description="Also revoke the generated credentials at the provider.")
        ] = False,
    ) -> dict[str, Any]:
        """Delete a secret rotation.

        By default the mapped secrets and the generated credentials survive.
        deleteSecrets=true deletes those secrets from the project, and
        revokeGeneratedCredentials=true revokes the credentials at the provider,
        breaking anything still using them. Neither can be undone.
        """
        return await client.request(
            "DELETE",
            f"{BASE}/{rotationType}/{rotationId}",
            params={
                "deleteSecrets": str(deleteSecrets).lower(),
                "revokeGeneratedCredentials": str(revokeGeneratedCredentials).lower(),
            },
        )

    @registry.tool(
        name="rotate-secrets-now",
        toolset="secrets",
        min_mode="write",
        endpoints=(("POST", f"{BASE}/{{rotationType}}/{{rotationId}}/rotate-secrets"),),
    )
    async def rotate_secrets_now(
        rotationType: Annotated[RotationType, ROTATION_TYPE_FIELD],
        rotationId: str,
    ) -> dict[str, Any]:
        """Rotate a rotation's credentials immediately, outside its schedule.

        The inactive credential is regenerated and becomes active; the one that
        was active stays valid only until the next rotation. Rotating twice in a
        row therefore invalidates whatever consumers were using before the first.
        """
        return await client.request("POST", f"{BASE}/{rotationType}/{rotationId}/rotate-secrets")

    @registry.tool(
        name="get-rotation-generated-credentials",
        toolset="secrets",
        min_mode="read-only",
        endpoints=(("GET", f"{BASE}/{{rotationType}}/{{rotationId}}/generated-credentials"),),
    )
    async def get_rotation_generated_credentials(
        rotationType: Annotated[RotationType, ROTATION_TYPE_FIELD],
        rotationId: str,
    ) -> dict[str, Any]:
        """Get the credentials a rotation generated, and which one is active.

        The response contains live credentials. They are masked when
        INFISICAL_REDACT_SECRET_VALUES is enabled.
        """
        result = await client.request("GET", f"{BASE}/{rotationType}/{rotationId}/generated-credentials")
        return redact(result, should_redact, GENERATED_CREDENTIAL_KEYS)
