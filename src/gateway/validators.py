"""Deterministic JSON Schema validation (subset) with bounded recursion.

Phase 4A: moved out of registry.py so both tool *definitions* and tool
*arguments* use one validator, with an explicit nesting-depth cap (Issue:
excessively nested schemas) and no coercion.
"""
from __future__ import annotations

from typing import Any, List

SUPPORTED_KEYWORDS = {
    "type", "properties", "required", "additionalProperties", "enum", "const",
    "items", "minimum", "maximum", "minLength", "maxLength", "minItems",
    "maxItems", "description", "title", "default", "$schema",
}

MAX_SCHEMA_DEPTH = 32


class ValidationFailure(Exception):
    def __init__(self, path: str, message: str) -> None:
        super().__init__(f"{path or '$'}: {message}")
        self.path = path
        self.message = message

    def as_dict(self) -> dict:
        return {"path": self.path or "$", "message": self.message}


def _type_ok(value: Any, t: str) -> bool:
    if t == "object":
        return isinstance(value, dict)
    if t == "array":
        return isinstance(value, list)
    if t == "string":
        return isinstance(value, str)
    if t == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if t == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if t == "boolean":
        return isinstance(value, bool)
    if t == "null":
        return value is None
    return False


def schema_depth(schema: Any, depth: int = 0) -> int:
    if depth > MAX_SCHEMA_DEPTH:
        return depth
    if not isinstance(schema, dict):
        return depth
    m = depth
    for sub in (schema.get("properties") or {}).values():
        m = max(m, schema_depth(sub, depth + 1))
    items = schema.get("items")
    if items:
        m = max(m, schema_depth(items, depth + 1))
    addl = schema.get("additionalProperties")
    if isinstance(addl, dict):
        m = max(m, schema_depth(addl, depth + 1))
    return m


def check_schema_is_sane(schema: dict) -> None:
    """Reject pathological schemas early (depth cap + type sanity)."""
    if schema_depth(schema) > MAX_SCHEMA_DEPTH:
        raise ValidationFailure("", f"schema exceeds maximum nesting depth {MAX_SCHEMA_DEPTH}")


def validate(schema: dict, value: Any, path: str = "", depth: int = 0) -> None:
    if depth > MAX_SCHEMA_DEPTH:
        raise ValidationFailure(path, f"value exceeds maximum nesting depth {MAX_SCHEMA_DEPTH}")
    if not isinstance(schema, dict):
        return
    if "const" in schema and value != schema["const"]:
        raise ValidationFailure(path, f"must equal const {schema['const']!r}")
    if "enum" in schema and value not in schema["enum"]:
        raise ValidationFailure(path, f"{value!r} not in enum {schema['enum']!r}")
    t = schema.get("type")
    if t is not None:
        allowed = t if isinstance(t, list) else [t]
        if not any(_type_ok(value, a) for a in allowed):
            raise ValidationFailure(path, f"expected type {'/'.join(allowed)}, got {type(value).__name__}")
    if isinstance(value, dict):
        props = schema.get("properties") or {}
        for req in schema.get("required") or []:
            if req not in value:
                raise ValidationFailure(path, f"missing required property {req!r}")
        addl = schema.get("additionalProperties", True)
        for key, sub in value.items():
            p = f"{path}.{key}" if path else key
            if key in props:
                validate(props[key], sub, p, depth + 1)
            elif addl is False:
                raise ValidationFailure(path, f"additional property {key!r} is not allowed")
            elif isinstance(addl, dict):
                validate(addl, sub, p, depth + 1)
    if isinstance(value, list):
        if "minItems" in schema and len(value) < schema["minItems"]:
            raise ValidationFailure(path, f"fewer than {schema['minItems']} items")
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            raise ValidationFailure(path, f"more than {schema['maxItems']} items")
        items = schema.get("items")
        if isinstance(items, dict):
            for i, v in enumerate(value):
                validate(items, v, f"{path}[{i}]", depth + 1)
    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            raise ValidationFailure(path, f"shorter than {schema['minLength']}")
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            raise ValidationFailure(path, f"longer than {schema['maxLength']}")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            raise ValidationFailure(path, f"below minimum {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            raise ValidationFailure(path, f"above maximum {schema['maximum']}")


def find_by_schema_property(schema: dict, name: str) -> bool:
    """True if a top-level property with `name` exists (used by the lab profile)."""
    return isinstance(schema, dict) and name in (schema.get("properties") or {})
