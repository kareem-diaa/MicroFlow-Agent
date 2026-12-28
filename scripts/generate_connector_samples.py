"""Synthetic sample files for the Egyptian connectors, written to data/samples/connectors/. Every name is fictional.

They are kept apart from the main demo data, so importing them is a separate step in the demo.
"""
from __future__ import annotations

import csv
import json
import os
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("MICROFLOW_SKIP_DOTENV", "1")

from backend.connectors.eta import example_document  # noqa: E402
from backend.connectors.paymob import signature  # noqa: E402

OUT = ROOT / "data" / "samples" / "connectors"
SELLER = "512884301"
DEMO_HMAC_SECRET = "demo-secret-not-real"


def paymob_event(n: int, egp: int, day: str, success: bool = True) -> dict:
    obj = {
        "id": 90000 + n, "pending": False, "amount_cents": egp * 100, "success": success, "is_auth": False, "is_capture": False,
        "is_standalone_payment": True, "is_voided": False, "is_refunded": False, "is_3d_secure": True, "integration_id": 1111,
        "has_parent_transaction": False, "order": {"id": 70000 + n}, "created_at": f"{day}T14:05:00.000000", "currency": "EGP",
        "error_occured": False, "owner": 2222, "source_data": {"type": "card" if n % 2 else "wallet", "pan": "2346", "sub_type": "MasterCard" if n % 2 else "wallet"},
    }
    return {"type": "TRANSACTION", "obj": obj, "hmac": signature(obj, DEMO_HMAC_SECRET)}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    docs = [
        example_document("ETA-2026-0201", SELLER, "Zamalek Pastry House", "411222333", 48_500.0, date(2026, 10, 5), "Net 30"),
        example_document("ETA-2026-0202", SELLER, "Heliopolis Hotel Supplies", "422333444", 91_200.0, date(2026, 10, 8), "السداد خلال ٤٥ يوم"),
        example_document("ETA-2026-0203", SELLER, "Maadi Corner Cafe", "433444555", 17_800.0, date(2026, 10, 12), ""),
    ]
    (OUT / "eta_einvoices.json").write_text(json.dumps({"documents": docs}, indent=2, ensure_ascii=False), encoding="utf-8")
    events = [paymob_event(1, 6_400, "2026-10-14"), paymob_event(2, 3_150, "2026-10-15"), paymob_event(3, 9_900, "2026-10-16", success=False),
              paymob_event(4, 5_275, "2026-10-17")]
    (OUT / "paymob_transactions.json").write_text(json.dumps(events, indent=2), encoding="utf-8")
    with (OUT / "ledger_arabic.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["رقم الفاتورة", "العميل", "النشاط", "المبلغ", "تاريخ الفاتورة", "تاريخ الاستحقاق", "تاريخ السداد"])
        w.writerow(["L-101", "مخبز النيل", "restaurant", "٢٢٥٠٠", "2026-09-20", "2026-10-20", ""])
        w.writerow(["L-102", "سوبر ماركت الأمل", "supermarket", "38,000", "2026-09-28", "2026-11-12", ""])
        w.writerow(["L-103", "مدرسة المستقبل", "school", "14500", "2026-08-01", "2026-08-31", "2026-09-09"])
    (OUT / "bank_messages.txt").write_text("\n".join([
        "تم إضافة تحويل انستاباي بمبلغ 7,200 جنيه الى حسابك بتاريخ 14/10/2026",
        "تم خصم مبلغ 2,350 جنيه من حسابك بتاريخ 15/10/2026 شراء من مورد دقيق",
        "InstaPay: you received EGP 4,100.00 in account **3301 on 16/10/2026",
        "Your account **3301 was debited EGP 1,250.00 on 17/10/2026 purchase",
    ]) + "\n", encoding="utf-8")
    (OUT / "whatsapp_chat.txt").write_text("\n".join([
        "12/10/2026, 10:15 - أبو أحمد: صباح الخير يا مدام منى",
        "12/10/2026, 10:17 - أبو أحمد: حولتلك 5000 جنيه على الحساب",
        "13/10/2026, 18:40 - Mona: استلمت، شكرًا",
        "15/10/2026, 09:05 - Mona: دفعت 1800 جنيه للنقل",
    ]) + "\n", encoding="utf-8")
    print(f"Wrote {len(list(OUT.iterdir()))} files to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
