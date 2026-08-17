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
"""

from __future__ import annotations

from typing import Annotated, Any, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError, create_model

from ._generated.permission_catalog import PERMISSION_SUBJECTS, SubjectSpec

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


def _operator_model(subject: str, key: str, operators: tuple[str, ...]) -> type[BaseModel]:
    fields: dict[str, Any] = {}
    for operator in operators:
        if operator in ("$in", "$all"):
            annotation: Any = list[str] | None
        elif operator == "$elemMatch":
            annotation = dict[str, str] | None
        else:
            annotation = str | None
        fields[operator] = (annotation, Field(default=None, description=OPERATOR_HELP.get(operator)))
    return create_model(
        f"{subject}_{key}_operators".replace("-", "_"),
        __config__=ConfigDict(extra="forbid"),
        **fields,
    )


def _conditions_model(subject: str, spec: SubjectSpec) -> type[BaseModel]:
    fields: dict[str, Any] = {}
    for key, operators in spec.conditions.items():
        operator_model = _operator_model(subject, key, operators)
        allowed = ", ".join(operators)
        fields[key] = (
            Union[str, operator_model, None],
            Field(default=None, description=f"Operators: {allowed}. A bare string means $eq."),
        )
    return create_model(
        f"{subject}_conditions".replace("-", "_"),
        __config__=ConfigDict(extra="forbid"),
        **fields,
    )


def _subject_model(subject: str, spec: SubjectSpec) -> type[BaseModel]:
    action_literal = Literal[spec.actions]  # type: ignore[valid-type]
    fields: dict[str, Any] = {
        "subject": (Literal[subject], Field(description=f"Resource type: {subject}")),  # type: ignore[valid-type]
        "action": (
            Union[action_literal, list[action_literal]],
            Field(description=f"One or more of: {', '.join(spec.actions)}"),
        ),
    }
    if spec.conditions:
        fields["conditions"] = (
            Union[_conditions_model(subject, spec), None],
            Field(default=None, description="Narrows the rule to matching resources."),
        )
    if spec.inverted:
        fields["inverted"] = (
            bool | None,
            Field(default=None, description="True turns this rule into a denial."),
        )
    return create_model(
        f"permission_{subject}".replace("-", "_"),
        __config__=ConfigDict(extra="forbid"),
        **fields,
    )


_MODELS = tuple(_subject_model(name, spec) for name, spec in sorted(PERMISSION_SUBJECTS.items()))

# Internal only - do not annotate a tool argument with this. See module docstring.
_PermissionEntry = Annotated[Union[_MODELS], Field(discriminator="subject")]  # type: ignore[valid-type]

_ADAPTER: TypeAdapter[list[_PermissionEntry]] = TypeAdapter(list[_PermissionEntry])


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
    for entry in raw:
        subject = entry.get("subject") if isinstance(entry, dict) else None
        if subject is not None and subject not in PERMISSION_SUBJECTS:
            raise PermissionValidationError(
                f"Unknown permission subject {subject!r}. "
                "Call describe-permission-subjects to list the valid subjects."
            )
    try:
        validated = _ADAPTER.validate_python(raw)
    except ValidationError as exc:
        raise PermissionValidationError(str(exc)) from None
    return [model.model_dump(exclude_none=True) for model in validated]


def describe_subjects(subject: str | None = None) -> dict[str, Any]:
    """Catalog data for the describe-permission-subjects tool."""
    if subject is not None and subject not in PERMISSION_SUBJECTS:
        raise PermissionValidationError(
            f"Unknown permission subject {subject!r}. "
            f"Valid subjects: {', '.join(sorted(PERMISSION_SUBJECTS))}"
        )
    names = [subject] if subject else sorted(PERMISSION_SUBJECTS)
    return {
        "subjects": {
            name: {
                "actions": list(PERMISSION_SUBJECTS[name].actions),
                "conditions": {
                    key: list(operators)
                    for key, operators in PERMISSION_SUBJECTS[name].conditions.items()
                },
                "supportsConditions": bool(PERMISSION_SUBJECTS[name].conditions),
                "supportsInverted": PERMISSION_SUBJECTS[name].inverted,
                **(
                    {"legacyActions": LEGACY_ACTIONS[name]}
                    if name in LEGACY_ACTIONS
                    else {}
                ),
            }
            for name in names
        },
        "operators": OPERATOR_HELP,
    }
