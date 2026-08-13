"""Tool modules. Each exposes `register(registry: ToolRegistry) -> None`."""

from __future__ import annotations

from types import ModuleType

TOOL_MODULES: tuple[ModuleType, ...] = ()
