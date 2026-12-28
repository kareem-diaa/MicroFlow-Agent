"""The contract every connector follows, and helpers they share."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

from ..parser import ParseError

ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩٫٬", "0123456789.,")


@dataclass
class ImportResult:
    kind: str  # "invoices" or "transactions"
    records: list[dict]
    warnings: list[str] = field(default_factory=list)


class Connector:
    id: str
    name: str
    produces: str
    formats: str
    basis: str  # where the format comes from: a published specification, or patterns from samples

    def matches(self, filename: str, data: bytes) -> bool:
        raise NotImplementedError

    def parse(self, filename: str, data: bytes, business_tax_id: str | None = None) -> ImportResult:
        raise NotImplementedError


def load_json(data: bytes) -> Any:
    try:
        return json.loads(data.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ParseError(f"Malformed JSON: {exc}") from exc


def normalise_digits(text: str) -> str:
    return text.translate(ARABIC_DIGITS)


def digits_only(value: Any) -> str:
    return re.sub(r"\D", "", str(value or ""))
