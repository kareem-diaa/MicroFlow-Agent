"""Egyptian Tax Authority (ETA) e-invoices.

Reads the JSON document structure published in the ETA eInvoicing SDK (Invoice v1.0):
https://sdk.invoicing.eta.gov.eg/documents/invoice-v1-0/

The official document has no due date and no payment status, so the due date comes from the free-text
`payment.terms` ("Net 45", "30 days", "خلال ٣٠ يوم"). When there are no terms, 30 days are assumed and
the import says so.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta

from ..parser import ParseError, _normalise_invoice
from .base import Connector, ImportResult, digits_only, load_json, normalise_digits

DEFAULT_TERMS_DAYS = 30


def terms_days(text: str | None) -> int | None:
    t = normalise_digits(text or "").lower()
    if re.search(r"cash|on delivery|immediate|نقد|فوري|عند الاستلام", t):
        return 0
    m = re.search(r"(?:net|صافي)\s*(\d{1,3})|(\d{1,3})\s*(?:days?|يوم|أيام|ايام)", t)
    return int(m.group(1) or m.group(2)) if m else None


class EtaInvoice(Connector):
    id = "eta_einvoice"
    name = "ETA e-invoice (Egyptian Tax Authority)"
    produces = "invoices"
    formats = "JSON"
    basis = "Published specification: ETA eInvoicing SDK, Invoice v1.0"

    def matches(self, filename: str, data: bytes) -> bool:
        return data.lstrip()[:1] in (b"{", b"[") and b'"dateTimeIssued"' in data and b'"receiver"' in data

    def parse(self, filename: str, data: bytes, business_tax_id: str | None = None) -> ImportResult:
        payload = load_json(data)
        if isinstance(payload, dict):
            docs = payload.get("documents") or [payload.get("document", payload)]
        else:
            docs = payload
        records, warnings = [], []
        for doc in docs:
            doc = doc.get("document", doc) if isinstance(doc, dict) else {}
            ref = str(doc.get("internalID") or doc.get("internalId") or "?")
            if str(doc.get("documentType", "")).lower() != "i":
                warnings.append(f"{ref}: skipped, only invoices (type I) are imported")
                continue
            issuer, receiver = doc.get("issuer") or {}, doc.get("receiver") or {}
            if business_tax_id and digits_only(issuer.get("id")) != digits_only(business_tax_id):
                warnings.append(f"{ref}: skipped, it was issued by another company")
                continue
            try:
                issued = datetime.fromisoformat(str(doc["dateTimeIssued"]).replace("Z", "+00:00")).date()
            except (KeyError, ValueError) as exc:
                raise ParseError(f"{ref}: dateTimeIssued is missing or invalid") from exc
            days = terms_days((doc.get("payment") or {}).get("terms"))
            if days is None:
                days = DEFAULT_TERMS_DAYS
                warnings.append(f"{ref}: no payment terms, {days} days assumed")
            records.append(_normalise_invoice({
                "invoice_number": ref, "buyer_name": receiver.get("name"), "buyer_tax_id": receiver.get("id"),
                "buyer_sector": "general", "amount": doc.get("totalAmount"), "currency": "EGP",
                "issue_date": issued.isoformat(), "due_date": (issued + timedelta(days=days)).isoformat(), "paid_date": None,
            }))
        if not records:
            raise ParseError("No importable ETA invoices found. " + "; ".join(warnings[:3]))
        return ImportResult("invoices", records, warnings)


def example_document(number: str, seller_tax_id: str, buyer: str, buyer_tax_id: str, total: float, issued: date, terms: str) -> dict:
    """Minimal document with the fields this connector reads (used to generate the sample file)."""
    return {
        "issuer": {"type": "B", "id": seller_tax_id, "name": "Al-Nour Bakery Supplies"},
        "receiver": {"type": "B", "id": buyer_tax_id, "name": buyer},
        "documentType": "I", "documentTypeVersion": "1.0", "dateTimeIssued": f"{issued.isoformat()}T09:00:00Z",
        "taxpayerActivityCode": "4630", "internalID": number, "payment": {"terms": terms},
        "totalSalesAmount": round(total / 1.14, 5), "netAmount": round(total / 1.14, 5),
        "taxTotals": [{"taxType": "T1", "amount": round(total - total / 1.14, 5)}], "totalAmount": total,
    }
