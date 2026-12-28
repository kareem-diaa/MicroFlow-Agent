"""Data connectors for the Egyptian market.

Each connector turns one outside format into MicroFlow's two canonical records (invoice, transaction).
Adding a source means adding one class to a module here and one line to REGISTRY.
"""
from __future__ import annotations

from .bank_messages import BankMessages
from .base import Connector, ImportResult
from .eta import EtaInvoice
from .ledger import ExcelLedger
from .paymob import Paymob
from .whatsapp import WhatsAppExport

REGISTRY: dict[str, Connector] = {c.id: c for c in (EtaInvoice(), Paymob(), ExcelLedger(), BankMessages(), WhatsAppExport())}


def detect(filename: str, data: bytes) -> Connector | None:
    return next((c for c in REGISTRY.values() if c.matches(filename, data)), None)


def catalogue() -> list[dict]:
    return [{"id": c.id, "name": c.name, "produces": c.produces, "formats": c.formats, "basis": c.basis} for c in REGISTRY.values()]


__all__ = ["REGISTRY", "Connector", "ImportResult", "catalogue", "detect"]
