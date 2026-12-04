"""Tool registry: validates and preserves client-declared tools (Phase 4A)."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .validators import ValidationFailure, check_schema_is_sane, validate

NAME_RE = r"^[A-Za-z0-9_-]{1,64}$"


@dataclass
class ToolSpec:
    name: str
    description: str
    input_schema: dict
    original: dict = field(default_factory=dict)


class Registry:
    def __init__(self) -> None:
        self._tools: Dict[str, ToolSpec] = {}

    def load(self, tools: List[dict], dialect: str) -> List[ToolSpec]:
        specs: List[ToolSpec] = []
        for raw in tools or []:
            if dialect == "anthropic":
                name, desc, sch = raw.get("name"), raw.get("description", ""), raw.get("input_schema") or {}
            else:
                fn = raw.get("function", raw)
                name, desc, sch = fn.get("name"), fn.get("description", ""), fn.get("parameters") or {}
            if not isinstance(name, str) or not re.match(NAME_RE, name):
                raise ValidationFailure("", f"tool name {name!r} invalid (expected {NAME_RE})")
            if not isinstance(sch, dict) or sch.get("type") != "object":
                raise ValidationFailure("", f"tool {name!r} schema must be type object")
            check_schema_is_sane(sch)
            spec = ToolSpec(name=name, description=desc, input_schema=sch, original=raw)
            specs.append(spec)
            self._tools[name] = spec
        return specs

    def get(self, name: str) -> Optional[ToolSpec]:
        return self._tools.get(name)

    def all(self) -> List[ToolSpec]:
        return list(self._tools.values())

    def names(self) -> List[str]:
        return sorted(self._tools)

    def validate_arguments(self, name: str, args: Any, max_bytes: int) -> Tuple[bool, List[dict]]:
        raw = json.dumps(args, default=str)
        if len(raw.encode()) > max_bytes:
            return False, [{"path": "$", "message": f"arguments exceed {max_bytes} bytes"}]
        spec = self.get(name)
        if spec is None:
            return False, [{"path": "$", "message": f"unknown tool {name!r}"}]
        try:
            validate(spec.input_schema, args)
            return True, []
        except ValidationFailure as f:
            return False, [f.as_dict()]
