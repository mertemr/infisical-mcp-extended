"""Project secret validation rules."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from ..registry import ToolRegistry

BASE = "/api/v1/secret-validation-rules"

RuleType = Literal["static-secrets", "dynamic-secrets", "secret-rotations"]

Provider = Literal[
    "sql-database",
    "milvus",
    "postgres-credentials",
    "mysql-credentials",
    "mssql-credentials",
    "oracledb-credentials",
    "unix-linux-local-account",
    "ldap-password",
]


class Constraints(BaseModel):
    """Length and pattern checks on a secret key, a secret value or a generated password."""

    model_config = ConfigDict(extra="forbid")

    minLength: int | None = None
    maxLength: int | None = None
    regexPattern: str | None = None
    requiredPrefix: str | None = None
    requiredSuffix: str | None = None


class ValueConstraints(Constraints):
    uniqueAcrossLastVersions: int | None = Field(
        default=None, description="Reject a value the secret held in its last N versions (1-25)."
    )
    uniqueWithinScope: bool | None = Field(
        default=None,
        description="Reject a value another secret in the rule's scope already holds. Needs blind indexing.",
    )


TYPE_FIELD = Field(description="Kind of rule; the `type` field of list-secret-validation-rules.")
SECRET_PATH_FIELD = Field(description="Path the rule covers; globs such as '/apps/**' work.")
KEY_FIELD = Field(description="static-secrets only: checked when a secret is created or renamed.")
VALUE_FIELD = Field(description="static-secrets only: checked when a secret is created or updated.")
PROVIDERS_FIELD = Field(
    description=(
        "dynamic-secrets: sql-database, milvus. secret-rotations: postgres-credentials, mysql-credentials, "
        "mssql-credentials, oracledb-credentials, unix-linux-local-account, ldap-password. "
        "Only credentials from a listed provider are constrained."
    )
)
PASSWORD_FIELD = Field(
    description="dynamic-secrets and secret-rotations only: replaces the provider's own password requirements."
)


def _dump(constraints: Constraints | dict[str, Any] | None) -> dict[str, Any] | None:
    return constraints.model_dump(exclude_none=True) if isinstance(constraints, BaseModel) else constraints


def _type_fields(
    type: RuleType,
    keyConstraints: Constraints | dict[str, Any] | None,
    valueConstraints: ValueConstraints | dict[str, Any] | None,
    providers: list[Provider] | None,
    passwordConstraints: Constraints | dict[str, Any] | None,
) -> dict[str, Any]:
    """The part of a rule body that depends on its type. A field of the other kind
    is refused rather than dropped, so a misdirected constraint is never lost silently."""
    if type == "static-secrets":
        if providers is not None or passwordConstraints is not None:
            raise ValueError("providers and passwordConstraints apply only to dynamic-secrets and secret-rotations")
        return {"keyConstraints": _dump(keyConstraints), "valueConstraints": _dump(valueConstraints)}
    if keyConstraints is not None or valueConstraints is not None:
        raise ValueError(f"keyConstraints and valueConstraints apply only to static-secrets, not {type}")
    return {"providers": providers, "passwordConstraints": _dump(passwordConstraints)}


def register(registry: ToolRegistry) -> None:
    client = registry.client

    @registry.tool(
        name="list-secret-validation-rules",
        toolset="secrets",
        min_mode="read-only",
        endpoints=(("GET", BASE),),
    )
    async def list_secret_validation_rules(projectId: str) -> dict[str, Any]:
        """List a project's secret validation rules of every type, with their scope and constraints."""
        return await client.request("GET", BASE, params={"projectId": projectId})

    @registry.tool(
        name="create-secret-validation-rule",
        toolset="secrets",
        min_mode="admin",
        endpoints=(
            ("POST", f"{BASE}/static-secrets"),
            ("POST", f"{BASE}/dynamic-secrets"),
            ("POST", f"{BASE}/secret-rotations"),
        ),
    )
    async def create_secret_validation_rule(
        projectId: str,
        type: Annotated[RuleType, TYPE_FIELD],
        name: str,
        secretPath: Annotated[str, SECRET_PATH_FIELD],
        environment: Annotated[str | None, Field(description="Environment slug. Omit to cover every one.")] = None,
        description: str | None = None,
        isActive: Annotated[bool | None, Field(description="False stores the rule without enforcing it.")] = None,
        keyConstraints: Annotated[Constraints | None, KEY_FIELD] = None,
        valueConstraints: Annotated[ValueConstraints | None, VALUE_FIELD] = None,
        providers: Annotated[list[Provider] | None, PROVIDERS_FIELD] = None,
        passwordConstraints: Annotated[Constraints | None, PASSWORD_FIELD] = None,
    ) -> dict[str, Any]:
        """Create a secret validation rule: project policy on the secrets under one
        path, in one environment or all of them.

        static-secrets rules constrain secret keys and values; a create, rename or
        update in scope that breaks an active rule is rejected. dynamic-secrets and
        secret-rotations rules constrain the passwords Infisical generates for the
        listed providers, and require providers and passwordConstraints.
        """
        if type != "static-secrets" and (providers is None or passwordConstraints is None):
            raise ValueError(f"type={type} requires providers and passwordConstraints")
        return await client.request(
            "POST",
            f"{BASE}/{type}",
            json={
                "projectId": projectId,
                "name": name,
                "secretPath": secretPath,
                "environment": environment,
                "description": description,
                "isActive": isActive,
                **_type_fields(type, keyConstraints, valueConstraints, providers, passwordConstraints),
            },
        )

    @registry.tool(
        name="update-secret-validation-rule",
        toolset="secrets",
        min_mode="admin",
        endpoints=(
            ("PATCH", f"{BASE}/static-secrets/{{ruleId}}"),
            ("PATCH", f"{BASE}/dynamic-secrets/{{ruleId}}"),
            ("PATCH", f"{BASE}/secret-rotations/{{ruleId}}"),
        ),
    )
    async def update_secret_validation_rule(
        ruleId: str,
        type: Annotated[RuleType, TYPE_FIELD],
        name: str | None = None,
        secretPath: Annotated[str | None, SECRET_PATH_FIELD] = None,
        environment: str | None = None,
        description: str | None = None,
        isActive: bool | None = None,
        keyConstraints: Annotated[Constraints | None, KEY_FIELD] = None,
        valueConstraints: Annotated[ValueConstraints | None, VALUE_FIELD] = None,
        providers: Annotated[list[Provider] | None, PROVIDERS_FIELD] = None,
        passwordConstraints: Annotated[Constraints | None, PASSWORD_FIELD] = None,
    ) -> dict[str, Any]:
        """Update a secret validation rule. Only supplied fields change.

        Send each constraints object complete, as read from
        list-secret-validation-rules; do not rely on a partial one being merged.
        Set isActive=false to pause a rule. An environment scope cannot be
        cleared here: recreate the rule to cover every environment.
        """
        return await client.request(
            "PATCH",
            f"{BASE}/{type}/{ruleId}",
            json={
                "name": name,
                "secretPath": secretPath,
                "environment": environment,
                "description": description,
                "isActive": isActive,
                **_type_fields(type, keyConstraints, valueConstraints, providers, passwordConstraints),
            },
        )

    @registry.tool(
        name="delete-secret-validation-rule",
        toolset="secrets",
        min_mode="admin",
        endpoints=(
            ("DELETE", f"{BASE}/static-secrets/{{ruleId}}"),
            ("DELETE", f"{BASE}/dynamic-secrets/{{ruleId}}"),
            ("DELETE", f"{BASE}/secret-rotations/{{ruleId}}"),
        ),
    )
    async def delete_secret_validation_rule(ruleId: str, type: Annotated[RuleType, TYPE_FIELD]) -> dict[str, Any]:
        """Delete a secret validation rule. Secrets in its scope stop being checked
        against it; update it with isActive=false to pause it instead."""
        return await client.request("DELETE", f"{BASE}/{type}/{ruleId}")
