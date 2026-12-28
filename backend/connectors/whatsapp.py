"""WhatsApp chat export: many small Egyptian businesses agree payments in chat.

Only messages that contain a payment word and an amount become transactions. The rest of the chat is
dropped in memory and never stored.
"""
from __future__ import annotations

import re
from datetime import date

from ..parser import ParseError
from .base import Connector, ImportResult, normalise_digits

_LINE = re.compile(r"^\u200e?\[?(\d{1,2})/(\d{1,2})/(\d{2,4}),?\s+\d{1,2}:\d{2}(?::\d{2})?\s*(?:[AaPp]\.?[Mm]\.?|ص|م)?\]?\s*(?:-\s*)?([^:]{1,60}):\s(.+)$")
_AMOUNT = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(ألف|الف|k)?\s*(?:egp|le|جنيه|ج\.م|جم)", re.I)
_IN = re.compile(r"\b(?:received|collected|paid you|transferred to you)\b|استلمت|حولتلك|حوّلتلك|دفعتلك|تم التحصيل", re.I)
_OUT = re.compile(r"\b(?:i paid|paid for|we paid)\b|دفعت|سددت", re.I)


class WhatsAppExport(Connector):
    id = "whatsapp_export"
    name = "WhatsApp chat export"
    produces = "transactions"
    formats = "TXT"
    basis = "WhatsApp's text export; payment words are matched by rules"

    def matches(self, filename: str, data: bytes) -> bool:
        lines = [ln for ln in data[:4000].decode("utf-8", errors="ignore").splitlines() if ln.strip()]
        return bool(lines) and sum(bool(_LINE.match(normalise_digits(ln))) for ln in lines) / len(lines) >= 0.5

    def parse(self, filename: str, data: bytes, business_tax_id: str | None = None) -> ImportResult:
        records, ignored = [], 0
        for line in data.decode("utf-8", errors="replace").splitlines():
            m = _LINE.match(normalise_digits(line).strip())
            if not m:
                continue
            day, month, year, _, text = m.groups()
            amount, incoming, outgoing = _AMOUNT.search(text), _IN.search(text), _OUT.search(text)
            if not amount or not (incoming or outgoing):
                ignored += 1
                continue
            try:
                d = date(int(year) + 2000 if int(year) < 100 else int(year), int(month), int(day))
            except ValueError:
                continue
            records.append({"txn_date": d, "description": "WhatsApp note: " + text[:120], "direction": "credit" if incoming else "debit",
                            "amount": round(float(amount.group(1).replace(",", "")) * (1000 if amount.group(2) else 1), 2),
                            "balance": None, "category": "customer_payment" if incoming else "other_out"})
        if not records:
            raise ParseError("No payment messages found in the chat")
        return ImportResult("transactions", records, [f"{ignored} other messages were ignored and not stored"] if ignored else [])
