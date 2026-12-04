"""Secret CRUD on the v4 API, with optional value redaction."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from ..redaction import MASK, SECRET_VALUE_KEYS, redact
from ..registry import ToolRegistry

BASE = "/api/v4/secrets"

SecretType = Literal["shared", "personal"]

# Reference trees carry each node's value under a bare `value` key, nested
# through untyped `children`, plus the fully expanded value at the top level.
REFERENCE_TREE_VALUE_KEYS = SECRET_VALUE_KEYS | frozenset({"value"})

TYPE_FIELD = Field(description="'personal' targets the caller's own override of a shared secret.")


class SecretMetadataEntry(BaseModel):
    """One key/value metadata pair on a secret."""

    model_config = ConfigDict(extra="forbid")

    key: str
    value: str | None = None
    isEncrypted: bool | None = None


class CreateSecretEntry(BaseModel):
    """One secret to create in a batch."""

    model_config = ConfigDict(extra="forbid")

    secretKey: str
    secretValue: str
    secretComment: str | None = None
    skipMultilineEncoding: bool | None = None
    secretMetadata: list[SecretMetadataEntry] | None = None
    tagIds: list[str] | None = None


class UpdateSecretEntry(BaseModel):
    """One secret to update in a batch. Only supplied fields change."""

    model_config = ConfigDict(extra="forbid")

    secretKey: str
    secretValue: str | None = None
    secretPath: str | None = Field(default=None, description="Overrides the batch secretPath for this secret.")
    newSecretName: str | None = Field(default=None, description="Rename the secret to this.")
    secretComment: str | None = None
    skipMultilineEncoding: bool | None = None
    tagIds: list[str] | None = None
    secretMetadata: list[SecretMetadataEntry] | None = None
    secretReminderNote: str | None = None
    secretReminderRepeatDays: int | None = None


class DeleteSecretEntry(BaseModel):
    """One secret to delete in a batch."""

    model_config = ConfigDict(extra="forbid")

    secretKey: str
    type: SecretType | None = None


def _dump(model: type[BaseModel], entries: list[Any] | None) -> list[dict[str, Any]] | None:
    # Direct calls hand over plain dicts; validating here applies extra="forbid" to them too.
    if entries is None:
        return None
    return [model.model_validate(entry).model_dump(exclude_none=True) for entry in entries]


def _mask_encrypted_metadata(node: Any, enabled: bool) -> Any:
    # redact() matches keys by name, but a metadata value is sensitive only when its own entry is marked isEncrypted.
    if not enabled:
        return node
    if isinstance(node, list):
        return [_mask_encrypted_metadata(item, enabled) for item in node]
    if not isinstance(node, dict):
        return node
    masked = {key: _mask_encrypted_metadata(value, enabled) for key, value in node.items()}
    if masked.get("isEncrypted") is True and "value" in masked:
        masked["value"] = MASK
    return masked


def register(registry: ToolRegistry) -> None:
    client = registry.client
    should_redact = registry.config.redact_secret_values

    @registry.tool(
        name="list-secrets",
        toolset="secrets",
        min_mode="read-only",
        endpoints=(("GET", BASE),),
    )
    async def list_secrets(
        projectId: str,
        environmentSlug: Annotated[str, Field(description="Environment slug, e.g. 'prod'.")],
        secretPath: str = "/",
        expandSecretReferences: bool = True,
        includeImports: bool = True,
        recursive: Annotated[bool, Field(description="Include secrets in nested folders.")] = False,
        tagSlugs: list[str] | None = None,
    ) -> dict[str, Any]:
        """List the secrets in a project environment and path."""
        result = await client.request(
            "GET",
            BASE,
            params={
                "projectId": projectId,
                "environment": environmentSlug,
                "secretPath": secretPath,
                "expandSecretReferences": str(expandSecretReferences).lower(),
                "includeImports": str(includeImports).lower(),
                "recursive": str(recursive).lower(),
                "tagSlugs": ",".join(tagSlugs) if tagSlugs else None,
            },
        )
        return redact(_mask_encrypted_metadata(result, should_redact), should_redact)

    @registry.tool(
        name="get-secret",
        toolset="secrets",
        min_mode="read-only",
        endpoints=(("GET", f"{BASE}/{{secretName}}"),),
    )
    async def get_secret(
        projectId: str,
        environmentSlug: str,
        secretName: str,
        secretPath: str = "/",
        expandSecretReferences: bool = True,
        includeImports: Annotated[
            bool,
            Field(
                description=(
                    "When the secret is absent, fall back to a matching secret reachable through a secret import."
                )
            ),
        ] = True,
        version: Annotated[int | None, Field(description="Fetch a specific version.")] = None,
        type: Annotated[SecretType | None, TYPE_FIELD] = None,
    ) -> dict[str, Any]:
        """Get one secret by name."""
        result = await client.request(
            "GET",
            f"{BASE}/{secretName}",
            params={
                "projectId": projectId,
                "environment": environmentSlug,
                "secretPath": secretPath,
                "expandSecretReferences": str(expandSecretReferences).lower(),
                "includeImports": str(includeImports).lower(),
                "version": version,
                "type": type,
            },
        )
        return redact(_mask_encrypted_metadata(result, should_redact), should_redact)

    @registry.tool(
        name="get-secret-by-id",
        toolset="secrets",
        min_mode="read-only",
        endpoints=(("GET", f"{BASE}/id/{{secretId}}"),),
    )
    async def get_secret_by_id(secretId: str) -> dict[str, Any]:
        """Get one secret by id, e.g. an id from list-secrets or an audit log."""
        result = await client.request("GET", f"{BASE}/id/{secretId}")
        return redact(_mask_encrypted_metadata(result, should_redact), should_redact)

    @registry.tool(
        name="get-secret-reference-tree",
        toolset="secrets",
        min_mode="read-only",
        endpoints=(("GET", f"{BASE}/{{secretName}}/secret-reference-tree"),),
    )
    async def get_secret_reference_tree(
        projectId: str,
        environmentSlug: str,
        secretName: str,
        secretPath: str = "/",
    ) -> dict[str, Any]:
        """Show the secrets this secret references, recursively, and its fully expanded value."""
        result = await client.request(
            "GET",
            f"{BASE}/{secretName}/secret-reference-tree",
            params={"projectId": projectId, "environment": environmentSlug, "secretPath": secretPath},
        )
        return redact(result, should_redact, REFERENCE_TREE_VALUE_KEYS)

    @registry.tool(
        name="get-secret-reference-dependency-tree",
        toolset="secrets",
        min_mode="read-only",
        endpoints=(("GET", f"{BASE}/{{secretName}}/reference-dependency-tree"),),
    )
    async def get_secret_reference_dependency_tree(
        projectId: str,
        environmentSlug: str,
        secretName: str,
        secretPath: str = "/",
    ) -> dict[str, Any]:
        """Show the secrets that depend on this secret through references, recursively.

        Check it before renaming or deleting a secret.
        """
        result = await client.request(
            "GET",
            f"{BASE}/{secretName}/reference-dependency-tree",
            params={"projectId": projectId, "environment": environmentSlug, "secretPath": secretPath},
        )
        return redact(result, should_redact, REFERENCE_TREE_VALUE_KEYS)

    @registry.tool(
        name="create-secret",
        toolset="secrets",
        min_mode="write",
        endpoints=(("POST", f"{BASE}/{{secretName}}"),),
    )
    async def create_secret(
        projectId: str,
        environmentSlug: str,
        secretName: str,
        secretValue: str | None = None,
        secretPath: str = "/",
        secretComment: str | None = None,
        tagIds: list[str] | None = None,
        type: Annotated[SecretType | None, TYPE_FIELD] = None,
        secretMetadata: list[SecretMetadataEntry] | None = None,
        skipMultilineEncoding: bool | None = None,
        secretReminderNote: str | None = None,
        secretReminderRepeatDays: Annotated[
            int | None, Field(description="Send a rotation reminder every this many days.")
        ] = None,
    ) -> dict[str, Any]:
        """Create a secret. An omitted value creates an empty secret."""
        result = await client.request(
            "POST",
            f"{BASE}/{secretName}",
            json={
                "projectId": projectId,
                "environment": environmentSlug,
                "secretPath": secretPath,
                "secretValue": secretValue if secretValue is not None else "",
                "secretComment": secretComment,
                "tagIds": tagIds,
                "type": type,
                "secretMetadata": _dump(SecretMetadataEntry, secretMetadata),
                "skipMultilineEncoding": skipMultilineEncoding,
                "secretReminderNote": secretReminderNote,
                "secretReminderRepeatDays": secretReminderRepeatDays,
            },
        )
        return redact(result, should_redact)

    @registry.tool(
        name="update-secret",
        toolset="secrets",
        min_mode="write",
        endpoints=(("PATCH", f"{BASE}/{{secretName}}"),),
    )
    async def update_secret(
        projectId: str,
        environmentSlug: str,
        secretName: str,
        secretValue: str | None = None,
        newSecretName: Annotated[str | None, Field(description="Rename the secret to this.")] = None,
        secretPath: str = "/",
        secretComment: str | None = None,
        tagIds: list[str] | None = None,
        type: Annotated[SecretType | None, TYPE_FIELD] = None,
        secretMetadata: list[SecretMetadataEntry] | None = None,
        skipMultilineEncoding: bool | None = None,
        secretReminderNote: str | None = None,
        secretReminderRepeatDays: Annotated[
            int | None, Field(description="Send a rotation reminder every this many days.")
        ] = None,
        secretReminderRecipients: Annotated[
            list[str] | None,
            Field(description="User ids to receive the reminder. Omitted means every project member."),
        ] = None,
    ) -> dict[str, Any]:
        """Update a secret's value, name, comment, tags, metadata or reminder. Only supplied fields change.

        tagIds and secretMetadata each replace the secret's whole tag set or
        metadata list, so include every entry it should keep.
        """
        result = await client.request(
            "PATCH",
            f"{BASE}/{secretName}",
            json={
                "projectId": projectId,
                "environment": environmentSlug,
                "secretPath": secretPath,
                "secretValue": secretValue,
                "newSecretName": newSecretName,
                "secretComment": secretComment,
                "tagIds": tagIds,
                "type": type,
                "secretMetadata": _dump(SecretMetadataEntry, secretMetadata),
                "skipMultilineEncoding": skipMultilineEncoding,
                "secretReminderNote": secretReminderNote,
                "secretReminderRepeatDays": secretReminderRepeatDays,
                "secretReminderRecipients": secretReminderRecipients,
            },
        )
        return redact(result, should_redact)

    @registry.tool(
        name="delete-secret",
        toolset="secrets",
        min_mode="write",
        endpoints=(("DELETE", f"{BASE}/{{secretName}}"),),
    )
    async def delete_secret(
        projectId: str,
        environmentSlug: str,
        secretName: str,
        secretPath: str = "/",
        type: Annotated[SecretType | None, TYPE_FIELD] = None,
    ) -> dict[str, Any]:
        """Delete a secret."""
        result = await client.request(
            "DELETE",
            f"{BASE}/{secretName}",
            json={
                "projectId": projectId,
                "environment": environmentSlug,
                "secretPath": secretPath,
                "type": type,
            },
        )
        return redact(result, should_redact)

    @registry.tool(
        name="create-secrets-batch",
        toolset="secrets",
        min_mode="write",
        endpoints=(("POST", f"{BASE}/batch"),),
    )
    async def create_secrets_batch(
        projectId: str,
        environmentSlug: str,
        secrets: list[CreateSecretEntry],
        secretPath: str = "/",
    ) -> dict[str, Any]:
        """Create several secrets in one environment and path in a single request.

        If any key already exists there, the whole batch fails.
        """
        result = await client.request(
            "POST",
            f"{BASE}/batch",
            json={
                "projectId": projectId,
                "environment": environmentSlug,
                "secretPath": secretPath,
                "secrets": _dump(CreateSecretEntry, secrets),
            },
        )
        return redact(result, should_redact)

    @registry.tool(
        name="update-secrets-batch",
        toolset="secrets",
        min_mode="write",
        endpoints=(("PATCH", f"{BASE}/batch"),),
    )
    async def update_secrets_batch(
        projectId: str,
        environmentSlug: str,
        secrets: list[UpdateSecretEntry],
        secretPath: str = "/",
        mode: Annotated[
            Literal["failOnNotFound", "ignore", "upsert"] | None,
            Field(description="Missing keys: failOnNotFound (default) fails the batch, ignore skips, upsert creates."),
        ] = None,
    ) -> dict[str, Any]:
        """Update several secrets in one environment in a single request. Only supplied fields change.

        An entry's tagIds and secretMetadata each replace that secret's whole tag
        set or metadata list, so include every entry it should keep.
        """
        result = await client.request(
            "PATCH",
            f"{BASE}/batch",
            json={
                "projectId": projectId,
                "environment": environmentSlug,
                "secretPath": secretPath,
                "mode": mode,
                "secrets": _dump(UpdateSecretEntry, secrets),
            },
        )
        return redact(result, should_redact)

    @registry.tool(
        name="delete-secrets-batch",
        toolset="secrets",
        min_mode="write",
        endpoints=(("DELETE", f"{BASE}/batch"),),
    )
    async def delete_secrets_batch(
        projectId: str,
        environmentSlug: str,
        secrets: list[DeleteSecretEntry],
        secretPath: str = "/",
    ) -> dict[str, Any]:
        """Delete several secrets from one environment and path in a single request."""
        result = await client.request(
            "DELETE",
            f"{BASE}/batch",
            json={
                "projectId": projectId,
                "environment": environmentSlug,
                "secretPath": secretPath,
                "secrets": _dump(DeleteSecretEntry, secrets),
            },
        )
        return redact(result, should_redact)

    @registry.tool(
        name="move-secrets",
        toolset="secrets",
        min_mode="write",
        endpoints=(("POST", f"{BASE}/move"),),
    )
    async def move_secrets(
        projectId: str,
        sourceEnvironment: str,
        destinationEnvironment: str,
        secretIds: Annotated[list[str], Field(description="Ids of secrets in the source environment and path.")],
        sourceSecretPath: str = "/",
        destinationSecretPath: str = "/",
        shouldOverwrite: Annotated[
            bool | None, Field(description="Overwrite secrets with the same key at the destination.")
        ] = None,
    ) -> dict[str, Any]:
        """Move secrets to another environment or folder of the same project. They leave the source."""
        return await client.request(
            "POST",
            f"{BASE}/move",
            json={
                "projectId": projectId,
                "sourceEnvironment": sourceEnvironment,
                "sourceSecretPath": sourceSecretPath,
                "destinationEnvironment": destinationEnvironment,
                "destinationSecretPath": destinationSecretPath,
                "secretIds": secretIds,
                "shouldOverwrite": shouldOverwrite,
            },
        )

    @registry.tool(
        name="duplicate-secret",
        toolset="secrets",
        min_mode="write",
        endpoints=(("POST", f"{BASE}/duplicate"),),
    )
    async def duplicate_secret(
        projectId: str,
        sourceEnvironment: str,
        destinationEnvironment: str,
        secretIds: Annotated[
            list[str], Field(description="Up to 50 ids of secrets in the source environment and path.")
        ],
        sourceSecretPath: str = "/",
        destinationSecretPath: str = "/",
        attributesToCopy: Annotated[
            dict[Literal["value", "comment", "tags", "metadata", "skipMultilineEncoding"], bool] | None,
            Field(description="What to copy besides the key. Every attribute defaults to false."),
        ] = None,
        shouldOverwrite: Annotated[
            bool | None,
            Field(description="Overwrite a secret with the same key at the destination instead of failing."),
        ] = None,
    ) -> dict[str, Any]:
        """Copy secrets into another environment or folder of the same project, keeping the originals.

        Only the key is copied unless attributesToCopy says otherwise: pass
        {"value": true} to copy the value too. Rotation and honey-token secrets
        cannot be duplicated.
        """
        return await client.request(
            "POST",
            f"{BASE}/duplicate",
            json={
                "projectId": projectId,
                "sourceEnvironment": sourceEnvironment,
                "sourceSecretPath": sourceSecretPath,
                "destinationEnvironment": destinationEnvironment,
                "destinationSecretPath": destinationSecretPath,
                "secretIds": secretIds,
                "attributesToCopy": attributesToCopy,
                "shouldOverwrite": shouldOverwrite,
            },
        )
