"""Paymob transaction callbacks (cards, wallets).

Field names and the HMAC-SHA512 signature follow Paymob's developer documentation:
https://developers.paymob.com/paymob-docs/developers/webhook-callbacks-and-hmac/hmac/hmac-transaction-callback

When PAYMOB_HMAC_SECRET is set, unsigned or wrongly signed records are refused.
"""
from __future__ import annotations

import hashlib
import hmac
import os
from datetime import datetime

from ..parser import ParseError
from .base import Connector, ImportResult, load_json

HMAC_FIELDS = ("amount_cents", "created_at", "currency", "error_occured", "has_parent_transaction", "id", "integration_id",
               "is_3d_secure", "is_auth", "is_capture", "is_refunded", "is_standalone_payment", "is_voided", "order.id", "owner",
               "pending", "source_data.pan", "source_data.sub_type", "source_data.type", "success")


def _text(value: object) -> str:
    return str(value).lower() if isinstance(value, bool) else "" if value is None else str(value)


def signature(obj: dict, secret: str) -> str:
    parts = []
    for path in HMAC_FIELDS:
        value: object = obj
        for key in path.split("."):
            value = value.get(key) if isinstance(value, dict) else None
        parts.append(_text(value))
    return hmac.new(secret.encode(), "".join(parts).encode(), hashlib.sha512).hexdigest()


class Paymob(Connector):
    id = "paymob"
    name = "Paymob payments"
    produces = "transactions"
    formats = "JSON"
    basis = "Published specification: Paymob transaction callback and HMAC"

    def matches(self, filename: str, data: bytes) -> bool:
        return b'"amount_cents"' in data and b'"TRANSACTION"' in data

    def parse(self, filename: str, data: bytes, business_tax_id: str | None = None) -> ImportResult:
        payload = load_json(data)
        secret = os.getenv("PAYMOB_HMAC_SECRET", "")
        records, warnings = [], []
        for event in payload if isinstance(payload, list) else [payload]:
            obj = event.get("obj") if isinstance(event, dict) else None
            if not isinstance(obj, dict) or event.get("type") != "TRANSACTION":
                continue
            ref = obj.get("id")
            if secret and not hmac.compare_digest(signature(obj, secret), str(event.get("hmac", ""))):
                raise ParseError(f"Paymob transaction {ref}: the signature is not valid")
            if not obj.get("success") or obj.get("pending") or obj.get("is_voided") or obj.get("is_refunded") or obj.get("error_occured"):
                warnings.append(f"Transaction {ref}: skipped, the payment did not complete")
                continue
            if obj.get("currency") != "EGP":
                warnings.append(f"Transaction {ref}: skipped, only EGP is supported")
                continue
            try:
                when, amount = datetime.fromisoformat(str(obj["created_at"])).date(), int(obj["amount_cents"]) / 100
            except (KeyError, ValueError, TypeError) as exc:
                raise ParseError(f"Paymob transaction {ref}: date or amount is invalid") from exc
            kind = (obj.get("source_data") or {}).get("type", "payment")
            records.append({"txn_date": when, "description": f"Paymob {kind} payment {ref}", "direction": "credit",
                            "amount": round(amount, 2), "balance": None, "category": "ipn_inflow"})
        if not records:
            raise ParseError("No completed Paymob payments found")
        return ImportResult("transactions", records, warnings)
