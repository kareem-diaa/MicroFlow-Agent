"""Checks tool arguments against the tool's schema before anything runs. See facts.py for answers and privacy.py for names."""
from __future__ import annotations

from typing import Any


def validate_args(schema: dict, args: Any) -> dict:
    """Small JSON-schema check: types, required fields, ranges, enums; unknown fields are refused."""
    if not isinstance(args, dict):
        raise ValueError("Arguments must be an object")
    props = schema.get("properties", {})
    extra = set(args) - set(props)
    if extra:
        raise ValueError(f"Unknown argument: {', '.join(sorted(extra))}")
    missing = [k for k in schema.get("required", []) if k not in args]
    if missing:
        raise ValueError(f"Missing argument: {', '.join(missing)}")
    types = {"string": str, "boolean": bool, "number": (int, float), "integer": int, "array": list}
    for key, value in args.items():
        spec = props[key]
        if not isinstance(value, types[spec["type"]]) or (isinstance(value, bool) and spec["type"] != "boolean"):
            raise ValueError(f"{key} must be a {spec['type']}")
        if "enum" in spec and value not in spec["enum"]:
            raise ValueError(f"{key} must be one of: {', '.join(spec['enum'])}")
        if "minimum" in spec and value < spec["minimum"] or "maximum" in spec and value > spec["maximum"]:
            raise ValueError(f"{key} must be between {spec.get('minimum')} and {spec.get('maximum')}")
        if spec["type"] == "array" and (len(value) > spec.get("maxItems", 50) or not all(isinstance(v, str) for v in value)):
            raise ValueError(f"{key} must be a short list of text values")
    return args
