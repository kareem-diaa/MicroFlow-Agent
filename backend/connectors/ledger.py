"""The owner's own Excel or CSV invoice ledger, with Arabic or English column names."""
from __future__ import annotations

import csv
import hashlib
import io
import zipfile
from datetime import date, datetime

from ..parser import ParseError, _normalise_invoice
from .base import Connector, ImportResult, normalise_digits

COLUMNS = {
    "invoice_number": ("invoice", "invoice no", "invoice number", "رقم الفاتورة", "فاتورة", "الفاتورة"),
    "buyer_name": ("customer", "buyer", "client", "العميل", "اسم العميل"),
    "buyer_tax_id": ("tax id", "customer tax id", "الرقم الضريبي", "رقم التسجيل الضريبي"),
    "buyer_sector": ("sector", "النشاط", "القطاع"),
    "amount": ("amount", "total", "المبلغ", "القيمة", "الإجمالي", "الاجمالي"),
    "issue_date": ("issue date", "date", "تاريخ الفاتورة", "التاريخ"),
    "due_date": ("due date", "due", "تاريخ الاستحقاق", "الاستحقاق"),
    "paid_date": ("paid date", "paid on", "تاريخ السداد", "تاريخ التحصيل"),
}
REQUIRED = ("invoice_number", "buyer_name", "amount", "issue_date", "due_date")
MAX_ROWS = 5000
MAX_UNZIPPED = 50 * 1024 * 1024


def _map_header(header: list[str]) -> dict[int, str]:
    found: dict[int, str] = {}
    for i, cell in enumerate(header):
        name = " ".join(str(cell or "").strip().lower().split())
        field = next((f for f, names in COLUMNS.items() if name in names), None)
        if field and field not in found.values():
            found[i] = field
    return found


def _cell(value: object) -> object:
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return normalise_digits(value).strip() if isinstance(value, str) else value


def _rows(filename: str, data: bytes) -> list[list[object]]:
    if data[:4] == b"PK\x03\x04":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                if sum(i.file_size for i in z.infolist()) > MAX_UNZIPPED:  # zip bomb guard
                    raise ParseError("The workbook is too large")
            from openpyxl import load_workbook
            sheet = load_workbook(io.BytesIO(data), read_only=True, data_only=True).worksheets[0]
            return [list(r) for r in sheet.iter_rows(max_row=MAX_ROWS + 1, values_only=True)]
        except ParseError:
            raise
        except Exception as exc:  # openpyxl raises many internal types on damaged files
            raise ParseError("Unreadable Excel file") from exc
    try:
        return [list(r) for r in csv.reader(io.StringIO(data.decode("utf-8-sig")))][: MAX_ROWS + 1]
    except UnicodeDecodeError as exc:
        raise ParseError("The CSV file must be saved as UTF-8") from exc


class ExcelLedger(Connector):
    id = "excel_ledger"
    name = "Excel or CSV invoice ledger"
    produces = "invoices"
    formats = "XLSX, CSV"
    basis = "Column names in Arabic or English, matched by the connector"

    def matches(self, filename: str, data: bytes) -> bool:
        if data[:4] != b"PK\x03\x04" and not filename.lower().endswith(".csv"):
            return False
        try:
            rows = _rows(filename, data)
        except ParseError:
            return False
        return bool(rows) and set(REQUIRED) <= set(_map_header([str(c or "") for c in rows[0]]).values())

    def parse(self, filename: str, data: bytes, business_tax_id: str | None = None) -> ImportResult:
        rows = _rows(filename, data)
        columns = _map_header([str(c or "") for c in rows[0]]) if rows else {}
        missing = [f for f in REQUIRED if f not in columns.values()]
        if missing:
            raise ParseError(f"Missing columns: {', '.join(missing)}")
        records, warnings = [], []
        for n, row in enumerate(rows[1:], start=2):
            raw = {field: _cell(row[i]) for i, field in columns.items() if i < len(row)}
            if all(v in (None, "") for v in raw.values()):
                continue
            if not raw.get("buyer_tax_id"):  # small customers often have none: use a stable label instead
                raw["buyer_tax_id"] = "NAME-" + hashlib.sha256(str(raw.get("buyer_name")).strip().lower().encode()).hexdigest()[:12]
            try:
                records.append(_normalise_invoice(raw))
            except ParseError as exc:
                warnings.append(f"Row {n}: skipped, {exc}")
        if not records:
            raise ParseError("No valid invoices in the ledger. " + "; ".join(warnings[:3]))
        return ImportResult("invoices", records, warnings)
