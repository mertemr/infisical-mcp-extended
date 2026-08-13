"""Tool modules. Each exposes `register(registry: ToolRegistry) -> None`."""

from __future__ import annotations

from types import ModuleType

from . import dynamic, environments, folders, governance, members, privileges, projects, raw, roles, secrets, syncs

TOOL_MODULES: tuple[ModuleType, ...] = (
    roles,
    members,
    privileges,
    projects,
    environments,
    secrets,
    folders,
    dynamic,
    syncs,
    governance,
    raw,
)
