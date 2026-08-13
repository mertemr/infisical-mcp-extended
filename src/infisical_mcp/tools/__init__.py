"""Tool modules. Each exposes `register(registry: ToolRegistry) -> None`."""

from __future__ import annotations

from types import ModuleType

from . import environments, folders, members, privileges, projects, roles, secrets

TOOL_MODULES: tuple[ModuleType, ...] = (
    roles,
    members,
    privileges,
    projects,
    environments,
    secrets,
    folders,
)
