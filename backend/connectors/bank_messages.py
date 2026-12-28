"""Bank and InstaPay notification messages, pasted or exported as text (Arabic or English).

There is no public specification for these messages, so this connector uses patterns built from synthetic
samples. Lines it does not understand are reported, never guessed.
"""
from __future__ import annotations

import re
from datetime import date

from ..parser import ParseError
from .base import Connector, ImportResult, normalise_digits

_AMOUNT = r"(?:EGP|LE|L\.E\.?|جم|جنيه|ج\.م)\s*([\d,]+(?:\.\d+)?)|([\d,]+(?:\.\d+)?)\s*(?:EGP|LE|L\.E\.?|جم|جنيه|ج\.م)"
_DATE = r"(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})"
_IN = r"received|credited|deposit|تم إضافة|تم اضافة|استلمت|إيداع|ايداع|تحويل وارد"
_OUT = r"debited|purchase|sent|withdraw|transfer to|تم خصم|خصم|شراء|سحب|تحويل صادر"
_INSTAPAY = r"instapay|ipn|انستا\s?باي|إنستا\s?باي"


class BankMessages(Connector):
    id = "bank_messages"
    name = "Bank and InstaPay messages"
    produces = "transactions"
    formats = "TXT"
    basis = "Patterns from synthetic samples (banks publish no standard)"

    def matches(self, filename: str, data: bytes) -> bool:
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            return False
        if data.lstrip()[:1] in (b"{", b"[", b"<"):
            return False
        lines = [ln for ln in text.splitlines() if ln.strip()]
        hits = sum(1 for ln in lines if re.search(rf"{_INSTAPAY}|account|acct|حساب", ln, re.I) and re.search(_AMOUNT, normalise_digits(ln), re.I))
        return bool(lines) and hits / len(lines) >= 0.6

    def parse(self, filename: str, data: bytes, business_tax_id: str | None = None) -> ImportResult:
        records, warnings = [], []
        for n, line in enumerate(data.decode("utf-8", errors="replace").splitlines(), start=1):
            text = normalise_digits(line).strip()
            if not text:
                continue
            amount, when = re.search(_AMOUNT, text, re.I), re.search(_DATE, text)
            incoming, outgoing = re.search(_IN, text, re.I), re.search(_OUT, text, re.I)
            if not amount or not when or bool(incoming) == bool(outgoing):
                warnings.append(f"Line {n}: not understood, skipped")
                continue
            day, month, year = (int(x) for x in when.groups())
            try:
                d = date(year + 2000 if year < 100 else year, month, day)
            except ValueError:
                warnings.append(f"Line {n}: invalid date, skipped")
                continue
            instant = bool(re.search(_INSTAPAY, text, re.I))
            records.append({"txn_date": d, "description": text[:200], "direction": "credit" if incoming else "debit",
                            "amount": round(float((amount.group(1) or amount.group(2)).replace(",", "")), 2), "balance": None,
                            "category": ("ipn_inflow" if instant else "customer_payment") if incoming else "other_out"})
        if not records:
            raise ParseError("No bank messages were understood")
        return ImportResult("transactions", records, warnings)
