"""Regenerate the permission catalog and API contract from Infisical's OpenAPI spec.

Usage:
    uv run python scripts/generate_from_openapi.py [--spec-url URL]

The spec is ~12.7 MB and is never committed. Both outputs are deterministic:
keys are sorted, so re-running on an unchanged spec produces no diff.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import httpx

DEFAULT_SPEC_URL = "https://app.infisical.com/api/docs/json"
ROLE_PATH = "/api/v1/projects/{projectId}/roles"
OUT_DIR = Path(__file__).resolve().parents[1] / "src/infisical_mcp/_generated"

HEADER = '''"""Generated from Infisical's OpenAPI spec. Do not edit by hand.

Regenerate with:
    uv run python scripts/generate_from_openapi.py
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SubjectSpec:
    """One permission subject: what it allows and how it can be narrowed."""

    actions: tuple[str, ...]
    conditions: dict[str, tuple[str, ...]]
    inverted: bool


PERMISSION_SUBJECTS: dict[str, SubjectSpec] = {
'''


def _literal_values(node: dict[str, Any]) -> tuple[str, ...]:
    """Collect the string enum values a schema node permits, in spec order."""
    if "enum" in node:
        return tuple(str(v) for v in node["enum"])
    if "const" in node:
        return (str(node["const"]),)
    for key in ("anyOf", "oneOf"):
        if key in node:
            seen: list[str] = []
            for variant in node[key]:
                for value in _literal_values(variant):
                    if value not in seen:
                        seen.append(value)
            return tuple(seen)
    if node.get("type") == "array" and "items" in node:
        return _literal_values(node["items"])
    return ()


def _condition_operators(node: dict[str, Any]) -> tuple[str, ...]:
    """Operators a single condition key accepts, e.g. ('$eq', '$ne', '$in', '$glob')."""
    candidates = node.get("anyOf") or node.get("oneOf") or [node]
    operators: list[str] = []
    for variant in candidates:
        if variant.get("type") == "object":
            for op in variant.get("properties", {}):
                if op not in operators:
                    operators.append(op)
    return tuple(operators)


def build_permission_catalog(spec: dict[str, Any]) -> dict[str, dict[str, Any]]:
    body = spec["paths"][ROLE_PATH]["post"]["requestBody"]["content"]["application/json"]
    variants = body["schema"]["properties"]["permissions"]["items"]
    variants = variants.get("anyOf") or variants.get("oneOf") or [variants]

    catalog: dict[str, dict[str, Any]] = {}
    for variant in variants:
        properties = variant.get("properties", {})
        subjects = _literal_values(properties.get("subject", {}))
        if not subjects:
            continue
        subject = subjects[0]
        conditions = {}
        condition_node = properties.get("conditions")
        if condition_node:
            for key, node in condition_node.get("properties", {}).items():
                conditions[key] = _condition_operators(node)
        catalog[subject] = {
            "actions": _literal_values(properties.get("action", {})),
            "conditions": conditions,
            "inverted": "inverted" in properties,
        }
    return catalog


def render_catalog(catalog: dict[str, dict[str, Any]]) -> str:
    lines = [HEADER]
    for subject in sorted(catalog):
        entry = catalog[subject]
        lines.append(f"    {subject!r}: SubjectSpec(")
        lines.append(f"        actions={entry['actions']!r},")
        if entry["conditions"]:
            lines.append("        conditions={")
            for key in sorted(entry["conditions"]):
                lines.append(f"            {key!r}: {entry['conditions'][key]!r},")
            lines.append("        },")
        else:
            lines.append("        conditions={},")
        lines.append(f"        inverted={entry['inverted']!r},")
        lines.append("    ),")
    lines.append("}\n")
    return "\n".join(lines)


def collect_segments(spec: dict[str, Any], prefix: str) -> tuple[str, ...]:
    """Second-level path segments under a prefix, e.g. every sync destination.

    Infisical publishes one literal path per destination rather than a
    templated one, so the segment list is the only machine-readable source.
    'options' is a sibling endpoint, not a destination, and is excluded.
    """
    found: set[str] = set()
    for path in spec["paths"]:
        if not path.startswith(prefix):
            continue
        rest = path[len(prefix) :].strip("/")
        if not rest:
            continue
        segment = rest.split("/")[0]
        if segment and segment != "options" and not segment.startswith("{"):
            found.add(segment)
    return tuple(sorted(found))


def build_api_contract(spec: dict[str, Any]) -> dict[str, Any]:
    contract: dict[str, Any] = {}
    for path, operations in sorted(spec["paths"].items()):
        entry: dict[str, Any] = {}
        for method, operation in operations.items():
            if not isinstance(operation, dict):
                continue
            schema = (
                operation.get("requestBody", {})
                .get("content", {})
                .get("application/json", {})
                .get("schema", {})
            )
            parameters = operation.get("parameters") or []
            entry[method.lower()] = {
                "body": sorted(schema.get("required", []) or []),
                "path": sorted(
                    p["name"] for p in parameters if p.get("in") == "path" and p.get("required")
                ),
                "query": sorted(
                    p["name"] for p in parameters if p.get("in") == "query" and p.get("required")
                ),
            }
        if entry:
            contract[path] = entry
    return contract


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--spec-url", default=DEFAULT_SPEC_URL)
    args = parser.parse_args()

    spec = httpx.get(args.spec_url, timeout=120.0, follow_redirects=True).json()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "__init__.py").write_text("", encoding="utf-8")

    catalog = build_permission_catalog(spec)
    destinations = collect_segments(spec, "/api/v1/secret-syncs/")
    rendered = render_catalog(catalog) + (
        f"\n\nSYNC_DESTINATIONS: tuple[str, ...] = {destinations!r}\n"
    )
    (OUT_DIR / "permission_catalog.py").write_text(rendered, encoding="utf-8")

    contract = build_api_contract(spec)
    (OUT_DIR / "api_contract.json").write_text(
        json.dumps(contract, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )

    print(
        f"{len(catalog)} permission subjects, {len(contract)} API paths, "
        f"{len(destinations)} sync destinations"
    )


if __name__ == "__main__":
    main()
