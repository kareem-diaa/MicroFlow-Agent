"""Safety around the language model.

  Pseudonymiser   customer and business names never leave the system; the model sees "Customer 3"
  number guard    every number in the model's answer must exist in a tool result, or the answer is rejected
  validate_args   tool arguments are checked against the tool's schema before anything runs
"""
from __future__ import annotations

import re
from typing import Any

_ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩٫٬", "0123456789.,")
_NUMBER = re.compile(
    r"(?<![\w.])[-−]?\d[\d,]*(?:\.\d+)?\s*(%|٪|k\b|K\b|m\b|M\b|million|thousand|ألف|الف|آلاف|مليون|في المية|بالمية)?")
_SCALE = {"k": 1e3, "thousand": 1e3, "ألف": 1e3, "الف": 1e3, "آلاف": 1e3, "m": 1e6, "million": 1e6, "مليون": 1e6}
_IDENTIFIER = re.compile(r"\b[A-Za-z]{2,}(?:-[A-Za-z0-9]+)*-\d+\b")


class Pseudonymiser:
    """Two-way mapping between real names and neutral labels."""

    def __init__(self, business: str, customers: list[str]):
        self._out = {business: "the business"} if business else {}
        for name in dict.fromkeys(customers):
            self._out.setdefault(name, f"Customer {len([v for v in self._out.values() if v.startswith('Customer')]) + 1}")
        self._back = {v: k for k, v in self._out.items() if v.startswith("Customer")}

    def hide(self, obj: Any) -> Any:
        if isinstance(obj, str):
            for real, label in sorted(self._out.items(), key=lambda kv: -len(kv[0])):
                obj = obj.replace(real, label)
            return obj
        if isinstance(obj, dict):
            return {k: self.hide(v) for k, v in obj.items()}
        if isinstance(obj, (list, tuple)):
            return [self.hide(v) for v in obj]
        return obj

    def reveal(self, text: str) -> str:
        return re.sub(r"Customer \d+", lambda m: self._back.get(m.group(0), m.group(0)), text)


def numbers_in(text: str) -> list[tuple[float, float, bool, str]]:
    """(value, rounding tolerance, is_percent, as written) for every number in a text."""
    text = _IDENTIFIER.sub(" ", text.translate(_ARABIC_DIGITS))
    out = []
    for m in _NUMBER.finditer(text):
        raw, unit = m.group(0).strip(), (m.group(1) or "").strip()
        digits = re.sub(r"[^\d.]", "", raw[: len(raw) - len(unit)] if unit else raw).rstrip(".")
        if not digits:
            continue
        scale = _SCALE.get(unit.lower(), 1.0)
        decimals = len(digits.split(".")[1]) if "." in digits else 0
        value = float(digits) * scale
        tolerance = 0.5 * 10 ** -decimals * scale
        if scale == 1 and not decimals:  # "about 28,000" is a fair rounding of 28,232
            zeros = len(digits) - len(digits.rstrip("0"))
            tolerance = 0.5 * 10 ** min(zeros, max(len(digits) - 2, 0)) if zeros else 0.5
        out.append((value, tolerance, unit in {"%", "٪", "في المية", "بالمية"}, raw))
    return out


def known_numbers(evidence: Any) -> set[float]:
    """Every number that appears anywhere in the tool results (list lengths included)."""
    found: set[float] = set()

    def walk(o: Any) -> None:
        if isinstance(o, bool) or o is None:
            return
        if isinstance(o, (int, float)):
            found.add(abs(float(o)))
        elif isinstance(o, str):
            found.update(abs(v) for v, *_ in numbers_in(o))
            found.update(float(d) for d in re.findall(r"\d+", o) if len(d) <= 4)
        elif isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, (list, tuple)):
            found.add(float(len(o)))
            for v in o:
                walk(v)

    walk(evidence)
    return found


def ungrounded_numbers(answer: str, evidence: Any) -> list[str]:
    """Numbers in the answer that no tool produced. An empty list means the answer is safe to show."""
    known = known_numbers(evidence)
    bad = []
    for value, tolerance, percent, raw in numbers_in(answer):
        candidates = [k * 100 for k in known if k <= 1.5] + list(known) if percent else known
        if not any(abs(value - k) <= tolerance + 1e-9 for k in candidates):
            bad.append(raw)
    return bad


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
