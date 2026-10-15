"""Permission models derived from the generated subject catalog.

Every subject gets its own model: `action` is a Literal over that subject's
actions, `conditions` exists only where the subject supports it and accepts
only that subject's keys and each key's own operators, and `inverted` exists
only where inversion is supported. The models are assembled into a
discriminated union on `subject`, used internally by `validate_permissions`.

The union is deliberately not exported: rendering it into a tool's JSON
Schema costs ~26k tokens per tool (51 subjects x their own actions/
conditions/operators), and it would be re-sent on every request across every
tool that took it as an argument. Tools instead declare their permissions
argument as `list[dict[str, Any]]` with `PERMISSIONS_ARG_DESCRIPTION` as its
description, and rely on `validate_permissions` at call time for the same
safety guarantees.

Organization roles draw on a separate catalog with its own subjects and
actions, so they get their own union, validated by `dump_org_permissions`.
"""

from __future__ import annotations

import functools
import operator
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError, create_model

from ._generated.permission_catalog import ORG_PERMISSION_SUBJECTS, PERMISSION_SUBJECTS, SubjectSpec

OPERATOR_HELP: dict[str, str] = {
    "$eq": "exact match",
    "$ne": "not equal",
    "$in": "matches any value in the list",
    "$glob": "wildcard match, e.g. /app/**",
    "$all": "matches only when every listed value is present",
    "$elemMatch": "matches a nested key/value pair",
}

# Actions Infisical still accepts but has superseded. Quoting its own docs on
# `secrets.read`: "This action is the equivalent of granting both describeSecret
# and readValue. The read action is considered legacy. You should use the
# describeSecret and/or readValue actions instead."
#
# They are not mutually exclusive: naming `read` beside either of the two is
# redundant, not invalid. The trap is the other direction — `read` alone already
# exposes secret values, so a role meant to grant metadata-only access must use
# describeSecret and must not fall back to read.
LEGACY_ACTIONS: dict[str, dict[str, Any]] = {
    "secrets": {
        "read": {
            "supersededBy": ["describeSecret", "readValue"],
            "note": (
                "Legacy: equivalent to granting describeSecret AND readValue, so it "
                "exposes secret values. Use describeSecret alone for metadata-only "
                "access, readValue alone to reveal values, or both together. Listing "
                "read alongside either is redundant rather than invalid."
            ),
        }
    }
}

PERMISSIONS_ARG_DESCRIPTION = (
    "Permission rules, as a list of objects. Each entry needs a 'subject', "
    "an 'action' (one action or a list of them), and optionally 'conditions' "
    "and 'inverted'. Actions, condition keys and operators differ per subject "
    "- call describe-permission-subjects first to get the valid values for the "
    "subject you want. Invalid combinations are rejected before any request is sent."
)


class PermissionValidationError(ValueError):
    """A permission entry does not fit the subject it names."""


def _operator_model(subject: str, key: str, operators: tuple[str, ...], prefix: str = "") -> type[BaseModel]:
    fields: dict[str, Any] = {}
    for operator_ in operators:
        if operator_ in ("$in", "$all"):
            annotation: Any = list[str] | None
        elif operator_ == "$elemMatch":
            annotation = dict[str, str] | None
        else:
            annotation = str | None
        fields[operator_] = (annotation, Field(default=None, description=OPERATOR_HELP.get(operator)))
    return create_model(
        f"{prefix}{subject}_{key}_operators".replace("-", "_"),
        __config__=ConfigDict(extra="forbid"),
        **fields,
    )


def _conditions_model(subject: str, spec: SubjectSpec, prefix: str = "") -> type[BaseModel]:
    fields: dict[str, Any] = {}
    for key, operators in spec.conditions.items():
        operator_model = _operator_model(subject, key, operators, prefix)
        allowed = ", ".join(operators)
        fields[key] = (
            str | operator_model | None,
            Field(default=None, description=f"Operators: {allowed}. A bare string means $eq."),
        )
    return create_model(
        f"{prefix}{subject}_conditions".replace("-", "_"),
        __config__=ConfigDict(extra="forbid"),
        **fields,
    )


def _subject_model(subject: str, spec: SubjectSpec, prefix: str = "") -> type[BaseModel]:
    action_literal = Literal[spec.actions]  # type: ignore[valid-type]
    fields: dict[str, Any] = {
        "subject": (Literal[subject], Field(description=f"Resource type: {subject}")),  # type: ignore[valid-type]
        "action": (
            action_literal | list[action_literal],
            Field(description=f"One or more of: {', '.join(spec.actions)}"),
        ),
    }
    if spec.conditions:
        fields["conditions"] = (
            _conditions_model(subject, spec, prefix) | None,
            Field(default=None, description="Narrows the rule to matching resources."),
        )
    if spec.inverted:
        fields["inverted"] = (
            bool | None,
            Field(default=None, description="True turns this rule into a denial."),
        )
    return create_model(
        f"{prefix}permission_{subject}".replace("-", "_"),
        __config__=ConfigDict(extra="forbid"),
        **fields,
    )


def _adapter(catalog: dict[str, SubjectSpec], prefix: str = "") -> TypeAdapter[list[Any]]:
    """The discriminated union over one catalog. The prefix keeps model names unique across catalogs."""
    models = tuple(_subject_model(name, spec, prefix) for name, spec in sorted(catalog.items()))
    # Internal only - do not annotate a tool argument with this. See module docstring.
    entry = Annotated[functools.reduce(operator.or_, models), Field(discriminator="subject")]  # type: ignore[valid-type]
    return TypeAdapter(list[entry])  # type: ignore[valid-type]


_ADAPTER = _adapter(PERMISSION_SUBJECTS)
_ORG_ADAPTER = _adapter(ORG_PERMISSION_SUBJECTS, "org_")


def _validate(
    raw: list[dict[str, Any]],
    catalog: dict[str, SubjectSpec],
    adapter: TypeAdapter[list[Any]],
    describe_tool: str,
) -> list[dict[str, Any]]:
    for entry in raw:
        subject = entry.get("subject") if isinstance(entry, dict) else None
        if subject is not None and subject not in catalog:
            raise PermissionValidationError(
                f"Unknown permission subject {subject!r}. Call {describe_tool} to list the valid subjects."
            )
    try:
        validated = adapter.validate_python(raw)
    except ValidationError as exc:
        raise PermissionValidationError(str(exc)) from None
    return [model.model_dump(exclude_none=True) for model in validated]


def _describe(
    catalog: dict[str, SubjectSpec],
    legacy: dict[str, dict[str, Any]],
    subject: str | None,
) -> dict[str, Any]:
    if subject is not None and subject not in catalog:
        raise PermissionValidationError(
            f"Unknown permission subject {subject!r}. Valid subjects: {', '.join(sorted(catalog))}"
        )
    names = [subject] if subject else sorted(catalog)
    return {
        "subjects": {
            name: {
                "actions": list(catalog[name].actions),
                "conditions": {key: list(operators) for key, operators in catalog[name].conditions.items()},
                "supportsConditions": bool(catalog[name].conditions),
                "supportsInverted": catalog[name].inverted,
                **({"legacyActions": legacy[name]} if name in legacy else {}),
            }
            for name in names
        },
        "operators": OPERATOR_HELP,
    }


def dump_permissions(permissions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Validate a tool's raw `permissions` argument and return API-ready dicts.

    Tools declare `permissions: list[dict[str, Any]]` (see the module
    docstring), so every entry is already a plain dict by the time it gets
    here — this is the one call site every tool module should use instead of
    calling `validate_permissions` directly.
    """
    return validate_permissions(permissions)


def validate_permissions(raw: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Validate permission entries and return API-ready dicts.

    Unset optional fields are dropped so Infisical never receives an explicit
    null where it expects an absent key.
    """
    return _validate(raw, PERMISSION_SUBJECTS, _ADAPTER, "describe-permission-subjects")


def dump_org_permissions(permissions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """`dump_permissions` for organization roles, checked against the org catalog."""
    return _validate(permissions, ORG_PERMISSION_SUBJECTS, _ORG_ADAPTER, "describe-org-permission-subjects")


def describe_subjects(subject: str | None = None) -> dict[str, Any]:
    """Catalog data for the describe-permission-subjects tool."""
    return _describe(PERMISSION_SUBJECTS, LEGACY_ACTIONS, subject)


def describe_org_subjects(subject: str | None = None) -> dict[str, Any]:
    """Catalog data for the describe-org-permission-subjects tool."""
    return _describe(ORG_PERMISSION_SUBJECTS, {}, subject)
