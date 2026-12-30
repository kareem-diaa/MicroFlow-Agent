"""What a language model may see.

  Uploaded text   customer names, invoice numbers and the business name are replaced by labels ("Customer 3",
                  "Invoice 7"). Text from an uploaded file therefore cannot reach the model, and neither can an
                  instruction hidden in it.
  Questions       only words on an approved list pass (vocabulary.py). Every other word is hidden, so a name does not have
                  to be recognised to be hidden. Phone numbers, e-mails, links, ID and account numbers are masked too.
                  Short numbers pass, because questions need them ("a loan of 50,000").
                  Limit: a name that is also an ordinary word can pass, for example "رمضان" or "كامل".
"""
from __future__ import annotations

import re
from typing import Any

from .vocabulary import known

DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")

_PATTERNS = (
    ("[link]", re.compile(r"(?:https?://|www\.)\S+", re.I)),
    ("[email]", re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")),
    ("[account]", re.compile(r"\bEG\d{2}(?:[ -]?\d){20,27}\b", re.I)),
    ("[number]", re.compile(r"(?<![\d,.])\+?\d(?:[ -]?\d){8,18}(?![\d,])")),  # phone, national ID, account: 9 digits or more
)

# These only decide whether a hidden word is reported as a name, and hide names that are also ordinary words.
_NAMES_EN = set("""ahmed ahmad mohamed mohammed muhammad mahmoud mostafa moustafa mustafa ali omar amr youssef yousef yusuf ibrahim khaled
hassan hussein hossam karim kareem tarek tariq sherif sameh samir said sayed walid waleed yasser ashraf ayman adel hany hani hesham hisham
magdy medhat nabil osama ramy rami sami tamer wael ziad fatma fatima aisha mona sara sarah nour noura heba hoda dina rania reem salma yasmin
yasmine mariam maryam marwa menna nada nadia nermin nesma aya doaa eman iman amira asmaa samar shaimaa george mina peter marina mary john abanoub bassem samira hatem fathy salah wagih emad reda shady fady wafaa hanaa""".split())
_NAMES_AR = set("""أحمد احمد محمد محمود مصطفى مصطفي علي عمر عمرو يوسف إبراهيم ابراهيم خالد حسن حسين حسام طارق شريف سامح سمير السيد وليد
ياسر أشرف اشرف أيمن ايمن عادل هاني هشام مجدي مدحت نبيل أسامة اسامة رامي سامي تامر وائل زياد فاطمة عائشة سارة نورا هبة هدى دينا رانيا
ريم سلمى ياسمين مريم مروة منة ندى نادية نرمين نسمة آية دعاء إيمان ايمان أميرة اميرة أسماء اسماء سمر شيماء جورج مينا بيتر مارينا ماري باسم كريم نور أمل امل سعيد جمال فتحي صلاح وجيه حاتم رضا عماد منى هناء سلامة نجيب أمين امين شادي فادي بسمة وفاء""".split())
_TITLES_AR = {"أستاذ", "استاذ", "الأستاذ", "الاستاذ", "الحاج", "حاج", "الحاجة", "مدام", "مستر", "دكتور", "الدكتور", "باشمهندس", "أبو", "ابو", "عم"}
_BUSINESS_AR = {"شركة", "محل", "مخبز", "مصنع", "مطعم", "مؤسسة", "فندق", "مدرسة"}
_GENERIC = set("hotel group food foods public hospital canteen supermarkets supermarket market company trading supplies restaurant cafe school shop store "
               "distributors workshop bakery pastry house center centre egypt cairo the and for".split())


class Pseudonymiser:
    """Two-way mapping between uploaded text and neutral labels."""

    def __init__(self, business: str, customers: list[str], invoices: list[str] | None = None):
        self._out: dict[str, str] = {}
        self._long: list[tuple[re.Pattern, str]] = []
        for prefix, values in (("Customer", customers), ("Invoice", invoices or [])):
            for k, value in enumerate(dict.fromkeys(v for v in values if v), start=1):
                self._out.setdefault(value, f"{prefix} {k}")
        self._back = {label: real for real, label in self._out.items()}
        if business:
            self._out[business] = "the business"
        for real, label in sorted(self._out.items(), key=lambda kv: -len(kv[0])):
            if len(real) >= 4 and re.search(r"[^\W\d]", real):  # "12" as an invoice number must not change "12 days"
                self._long.append((re.compile(rf"(?<!\w){re.escape(real)}(?!\w)", re.I), label))
        words: dict[str, set[str]] = {}
        for name in dict.fromkeys(customers):
            for w in re.findall(r"[^\W\d_]{4,}", name.lower()):
                if w not in _GENERIC:
                    words.setdefault(w, set()).add(self._out[name])
        self._single = {w: next(iter(labels)) for w, labels in words.items() if len(labels) == 1}

    def hide(self, obj: Any) -> Any:
        """Replace known names and invoice numbers anywhere in a tool result."""
        if isinstance(obj, str):
            if obj in self._out:
                return self._out[obj]
            for pattern, label in self._long:
                obj = pattern.sub(label, obj)
            return obj
        if isinstance(obj, dict):
            return {k: self.hide(v) for k, v in obj.items()}
        if isinstance(obj, (list, tuple)):
            return [self.hide(v) for v in obj]
        return obj

    def reveal(self, obj: Any) -> Any:
        """Labels back to real values, for the arguments of a tool call."""
        if isinstance(obj, str):
            return self._back.get(obj, obj)
        if isinstance(obj, dict):
            return {k: self.reveal(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [self.reveal(v) for v in obj]
        return obj

    def hide_question(self, text: str) -> tuple[str, dict[str, int]]:
        """A question ready for the model, and how many things were masked."""
        masked = {"private_numbers": 0, "unknown_names": 0, "other_words": 0}
        text = self.hide(text.translate(DIGITS))
        for label, pattern in _PATTERNS:
            text, count = pattern.subn(label, text)
            masked["private_numbers"] += count
        text, masked["unknown_names"], masked["other_words"] = self._names(text)
        return text, masked

    def _names(self, text: str) -> tuple[str, int, int]:
        """Hide every word that is not on the approved list. Returns the text, the likely names and the other hidden words."""
        tokens = re.findall(r"\[\w+\]|(?:Customer|Invoice) \d+|[^\W\d_][\u064B-\u0652\w'’-]*|.", text, re.S)
        out, names, others, previous, gap = [], 0, 0, "", ""
        for t in tokens:
            if not t.strip():
                gap = t
                continue
            if t[0].isalpha() and not re.fullmatch(r"(?:Customer|Invoice) \d+", t):
                low = t.lower()
                arabic = t[1:] if t[:1] in "ولبف" and t[1:] in _NAMES_AR else t
                likely = low.split("'")[0].split("’")[0] in _NAMES_EN or arabic in _NAMES_AR or (previous in _TITLES_AR | _BUSINESS_AR and not known(t))
                if low in self._single:
                    t = self._single[low]
                elif likely or not known(t):
                    title = likely or t[0].isupper()
                    t = "[name]" if title else "[word]"
                    if out and out[-1] == t:  # "Ahmed Samir" is one name
                        previous, gap = "", ""
                        continue
                    names, others = names + title, others + (not title)
            out += [gap, t] if gap else [t]
            previous, gap = t, ""
        return "".join(out), names, others
