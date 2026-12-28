"""Message drafts in Egyptian Arabic and English. The code inserts names, amounts and dates, never the LLM."""
from __future__ import annotations

from datetime import date


def _egp(x: float) -> str:
    return f"{x:,.0f}"


def _weeks_ar(n: int) -> str:
    return {1: "أسبوع", 2: "أسبوعين"}.get(n, f"{n} أسابيع")


def reminder(invoices: list[dict], business: str, as_of: date, language: str = "ar") -> str:
    """One polite message per customer, even when several invoices are open."""
    customer, total = invoices[0]["buyer_name"], sum(i["amount"] for i in invoices)
    lines = []
    for inv in invoices:
        late = (as_of - inv["due_date"]).days
        due = f"{inv['due_date']:%d/%m/%Y}"
        if language == "en":
            lines.append(f"- {inv['invoice_number']}: EGP {_egp(inv['amount'])}, due {due}" + (f" ({late} days late)" if late > 0 else ""))
        else:
            lines.append(f"- {inv['invoice_number']}: {_egp(inv['amount'])} جنيه، ميعادها {due}" + (f" (عدّى عليها {late} يوم)" if late > 0 else ""))
    body = "\n".join(lines)
    if language == "en":
        return (f"Dear {customer}, this is {business}. A friendly reminder about your open invoices, EGP {_egp(total)} in total:\n{body}\n"
                "Could you confirm the payment dates? Thank you.")
    return (f"السلام عليكم، مع حضراتكم {business}.\nبنفكّر {customer} بالفواتير المفتوحة، بإجمالي {_egp(total)} جنيه:\n{body}\n"
            "ممكن تأكدوا لنا مواعيد التحويل؟ شكرًا جدًا على تعاونكم.")


def supplier_request(business: str, share: float, weeks: int, language: str = "ar") -> str:
    if language == "en":
        return (f"Hello, this is {business}. We would like to pay {share:.0%} of each of our next bills {weeks} weeks later, "
                f"and the rest on the usual date. Would that work for you?")
    return (f"السلام عليكم، مع حضراتكم {business}. حابين نأجّل {share * 100:.0f}٪ من كل فاتورة جاية لمدة {_weeks_ar(weeks)}، "
            f"والباقي هيتدفع في ميعاده العادي. هل ده يناسب حضراتكم؟")


def discount_offer(inv: dict, business: str, rate: float, days: int, language: str = "ar") -> str:
    net = inv["amount"] * (1 - rate)
    if language == "en":
        return (f"Dear {inv['buyer_name']}, {business} offers you {rate:.0%} off invoice {inv['invoice_number']} if you pay within "
                f"{days} days: EGP {_egp(net)} instead of EGP {_egp(inv['amount'])}.")
    return (f"السلام عليكم {inv['buyer_name']}، {business} بتقدّم لكم خصم {rate * 100:.0f}٪ على الفاتورة رقم {inv['invoice_number']} "
            f"لو اتدفعت خلال {days} أيام: {_egp(net)} جنيه بدل {_egp(inv['amount'])} جنيه.")
