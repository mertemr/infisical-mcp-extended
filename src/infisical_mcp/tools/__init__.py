"""Tool modules. Each exposes `register(registry: ToolRegistry) -> None`."""

from __future__ import annotations

from types import ModuleType

from . import members, privileges, roles

TOOL_MODULES: tuple[ModuleType, ...] = (roles, members, privileges)
