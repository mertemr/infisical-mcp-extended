"""Tool modules. Each exposes `register(registry: ToolRegistry) -> None`."""

from __future__ import annotations

from types import ModuleType

from . import (
    access,
    dynamic,
    environments,
    folders,
    governance,
    identities,
    kms,
    members,
    org,
    privileges,
    projects,
    raw,
    roles,
    rotations,
    secrets,
    syncs,
    validation_rules,
)

TOOL_MODULES: tuple[ModuleType, ...] = (
    roles,
    members,
    privileges,
    projects,
    environments,
    secrets,
    folders,
    validation_rules,
    dynamic,
    rotations,
    syncs,
    governance,
    access,
    org,
    identities,
    kms,
    raw,
)
