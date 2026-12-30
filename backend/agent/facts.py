"""Every sentence the agent can show, written by code from the tools' results.

The language model never writes a number, a claim or a sentence for the owner. It picks facts by their id, and this
module writes them. A cost therefore always stands next to its own label, and "approved" or "sent" can only appear
when the database says so (see `_status`).

`needs` lists facts that must be shown together, so the model cannot give a cost and leave out the risk.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

FACTORS_AR = {
    "liquidity_buffer": "الكاش الاحتياطي", "digital_footprint": "التحصيل الإلكتروني", "net_cash_margin": "اللي بيدخل مقابل اللي بيخرج",
    "receivables_quality": "سرعة دفع العملاء", "inflow_stability": "ثبات الدخل الشهري", "buyer_concentration": "توزيع المبيعات على العملاء",
    "obligation_consistency": "انتظام المصاريف الثابتة",
}


@dataclass(frozen=True)
class Fact:
    id: str
    en: str
    ar: str
    tool: str = ""
    needs: tuple[str, ...] = ()

    def text(self, language: str) -> str:
        return self.ar if language == "ar" else self.en


def n(x: float) -> str:
    return f"{x:,.0f}"


def pct(x: float) -> str:
    return f"{x * 100:.0f}%"


MONTHS_AR = ("يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر")


def day(iso: str, ar: bool) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} {MONTHS_AR[d.month - 1] if ar else d.strftime('%B')} {d.year}"


def invoices(count: int, ar: bool) -> str:
    if ar:
        return "فاتورة واحدة" if count == 1 else "فاتورتين" if count == 2 else f"{count} فواتير" if count <= 10 else f"{count} فاتورة"
    return "1 invoice" if count == 1 else f"{count} invoices"


def weeks_ar(count: int) -> str:
    return {1: "أسبوع", 2: "أسبوعين"}.get(count, f"{count} أسابيع")


# -- always available ---------------------------------------------------------------
GENERAL = (
    Fact("help.topics", "Ask me about your cash, late customers, your score, financing, or what to do so you do not run out of money.",
         "اسألني عن السيولة، أو مين هيتأخر في الدفع، أو التقييم، أو التمويل، أو أعمل إيه عشان الكاش ما يخلصش."),
    Fact("help.not_in_data", "I cannot answer that from your data.", "مقدرش أجاوب على ده من البيانات اللي عندي."),
    Fact("help.unknown_name", "You mentioned a name that is not in your data, so I could not look it up.",
         "ذكرت اسم مش موجود في بياناتك، فمقدرتش أدوّر عليه."),
    Fact("help.unclear", "A word in your question was hidden to protect private details, so I did not understand it. Please ask in other words.",
         "في كلمة في سؤالك اتخفت عشان نحمي البيانات الخاصة، فمفهمتش قصدك. اسأل بكلمات تانية."),
    Fact("limits.no_actions", "I can only prepare drafts. I cannot send, approve or pay anything; that is your decision.",
         "أنا بجهّز مسودات بس. مقدرش أبعت أو أوافق أو أدفع، القرار قرارك."),
)


# -- one builder per tool -------------------------------------------------------------
def _forecast(r: dict) -> list[Fact]:
    neg = r["first_negative_week"]
    out = [Fact("cash.today", f"You have EGP {n(r['start_balance'])} today.", f"معاك دلوقتي {n(r['start_balance'])} جنيه."),
           Fact("cash.lowest", f"The lowest expected balance is EGP {n(r['lowest_balance'])}.", f"أقل رصيد متوقع {n(r['lowest_balance'])} جنيه."),
           Fact("cash.if_late", f"If customers pay 3 weeks later than expected, the lowest balance is EGP {n(r['lowest_balance_if_customers_pay_3_weeks_later'])}.",
                f"لو العملاء اتأخروا 3 أسابيع زيادة، أقل رصيد هيبقى {n(r['lowest_balance_if_customers_pay_3_weeks_later'])} جنيه."),
           Fact("cash.buffer", f"A safe reserve of 7 days of spending is EGP {n(r['seven_day_buffer'])}.", f"الاحتياطي الآمن لمصاريف 7 أيام هو {n(r['seven_day_buffer'])} جنيه.")]
    if neg:
        out.append(Fact("cash.runs_out", f"Cash is expected to run out in week {neg['week']} (from {neg['starting']}).",
                        f"متوقع إن الكاش يخلص في الأسبوع رقم {neg['week']} (بداية من {neg['starting']})."))
    else:
        out.append(Fact("cash.stays_positive", "Cash is expected to stay above zero for the next 13 weeks.", "متوقع إن الكاش يفضل موجب الـ 13 أسبوع الجايين."))
    return out


def _late(r: dict) -> list[Fact]:
    if not r["open_invoices"]:
        return [Fact("late.none", "You have no open invoices.", "مفيش فواتير مفتوحة.")]
    low, high = r["error_band_days_80_percent"]
    out = [Fact("late.total", f"Customers owe you EGP {n(r['total_owed'])} in {invoices(r['open_invoices'], False)}.",
                f"ليك عند العملاء {n(r['total_owed'])} جنيه في {invoices(r['open_invoices'], True)}."),
           Fact("late.accuracy", f"These dates are predictions. In 8 of 10 cases the real date was between {abs(low):.0f} days earlier and {high:.0f} days later (synthetic data).",
                f"التواريخ دي توقعات. في 8 من كل 10 حالات الدفع الفعلي كان بين {abs(low):.0f} يوم أبدر و{high:.0f} يوم متأخر عن التوقع (بيانات تجريبية).")]
    for k, i in enumerate(r["slowest"], start=1):
        late = max(0, round(i["predicted_days_late"]))
        out.append(Fact(f"late.{k}", f"{i['customer']} is expected to pay invoice {i['invoice']} (EGP {n(i['amount'])}) about {late} days late.",
                        f"متوقع إن {i['customer']} يدفع الفاتورة {i['invoice']} ({n(i['amount'])} جنيه) متأخر حوالي {late} يوم."))
    return out


def _steps(actions: list[dict], ar: bool) -> str:
    parts = []
    for a in actions:
        count = len(a.get("invoice_numbers", []))
        parts.append({
            "send_reminders": lambda: f"تفكّر العملاء بـ {invoices(count, True)}" if ar else f"remind customers about {invoices(count, False)}",
            "extend_supplier_terms": lambda: f"تطلب من الموردين {weeks_ar(a['weeks'])} زيادة على {pct(a['share'])} من كل فاتورة" if ar
            else f"ask suppliers for {a['weeks']} more weeks on {pct(a['share'])} of each bill",
            "offer_early_payment_discount": lambda: f"تعرض خصم {pct(a['discount_rate'])} على الفاتورة {a['invoice_numbers'][0]} لو اتدفعت بدري" if ar
            else f"offer {pct(a['discount_rate'])} off invoice {a['invoice_numbers'][0]} for early payment",
            "factor_invoices": lambda: f"تبيع {invoices(count, True)} لشركة تخصيم مقابل {n(a['amount'])} جنيه" if ar
            else f"sell {invoices(count, False)} to a factoring company for EGP {n(a['amount'])}",
            "take_loan": lambda: f"تاخد قرض {n(a['amount'])} جنيه" if ar else f"take a loan of EGP {n(a['amount'])}",
        }[a["type"]]())
    return "، و".join(parts) if ar else ", ".join(parts)


def _case_risk(r: dict, case: str) -> float | None:
    options = next((c["options"] for c in r.get("cases", []) if c["case"] == case), [])
    return next((o["shortfall_risk"] for o in options if o["name"] == "Rescue plan"), None)


def _assumption(r: dict) -> Fact:
    """Always shown with the cost: the plan depends on other people, and this is what happens when they refuse."""
    worst = _case_risk(r, "pessimistic")
    if worst is None or worst <= r["plan"]["shortfall_risk"]:
        return Fact("plan.assumption", "The plan stays as safe even if customers and suppliers refuse.", "الخطة بتفضل آمنة بنفس الدرجة حتى لو العملاء والموردين رفضوا.")
    return Fact("plan.assumption", f"This assumes that customers and suppliers respond as we expect. If nobody agrees and you change nothing, the chance rises to {pct(worst)}.",
                f"ده بافتراض إن العملاء والموردين هيستجيبوا زي ما متوقعين. لو محدش وافق وإنت ما غيرتش حاجة، الاحتمال هيزيد لـ {pct(worst)}.")


def _fallback(f: dict) -> Fact | None:
    if not f.get("needed"):
        return None
    if not f["found"]:
        return Fact("plan.fallback", "If nobody agrees, I did not find a safe fallback with the test lenders. Talk to your advisor before you start.",
                    "لو محدش وافق، ملقيتش خطة بديلة آمنة عند شركات التمويل التجريبية. كلّم المستشار قبل ما تبدأ.")
    count = len(f["also_sell"])
    sell_en = f"sell {count} more invoice this week for EGP {n(f['also_sell_amount'])}, then " if count else ""
    sell_ar = f"بيع {invoices(count, True)} زيادة الأسبوع ده مقابل {n(f['also_sell_amount'])} جنيه، وبعدين " if count else ""
    return Fact(
        "plan.fallback",
        f"If nobody agrees: {sell_en}decide by {day(f['decide_by'], False)} on a loan of EGP {n(f['loan'])}. "
        f"The total cost becomes EGP {n(f['total_cost'])}, and the chance of running out of cash is {pct(f['shortfall_risk'])}.",
        f"لو محدش وافق: {sell_ar}قرر قبل {day(f['decide_by'], True)} تاخد قرض {n(f['loan'])} جنيه. "
        f"التكلفة الكلية هتبقى {n(f['total_cost'])} جنيه، واحتمال إن الكاش يخلص {pct(f['shortfall_risk'])}.")


def _rescue(r: dict) -> list[Fact]:
    if not r["needed"]:
        return [Fact("plan.not_needed", "Cash stays positive for the next 13 weeks. You do not need to borrow.",
                     "مفيش خطر على السيولة الـ 13 أسبوع الجايين، ومش محتاج تستلف.")]
    p, out = r["plan"], []
    single = {a["name"]: a for a in r["alternatives"] if a["meets_target"]}
    loan, sell = single.get("Loan only"), single.get("Factoring only")
    safe = () if p["meets_target"] else ("plan.not_safe",)
    out += [
        Fact("plan.steps", f"The rescue plan: {_steps(r['actions'], False)}.", f"خطة الإنقاذ: {_steps(r['actions'], True)}.", needs=("plan.cost",)),
        Fact("plan.cost", f"The rescue plan costs EGP {n(p['total_cost'])}.", f"تكلفة خطة الإنقاذ {n(p['total_cost'])} جنيه.",
             needs=("plan.risk", "plan.assumption", *safe)),
        Fact("plan.risk", f"With the rescue plan, the chance of running out of cash is {pct(p['shortfall_risk'])}.",
             f"مع خطة الإنقاذ، احتمال إن الكاش يخلص {pct(p['shortfall_risk'])}.", needs=safe),
        _assumption(r),
        Fact("plan.borrowed", f"The rescue plan borrows EGP {n(p['borrowed'])}.", f"خطة الإنقاذ فيها تمويل بقيمة {n(p['borrowed'])} جنيه."),
        Fact("plan.lowest", f"With the rescue plan, the lowest expected balance is EGP {n(p['lowest_balance'])}.",
             f"مع خطة الإنقاذ، أقل رصيد متوقع {n(p['lowest_balance'])} جنيه."),
    ]
    if safe:
        out.append(Fact("plan.not_safe", "This is the best plan found, but it is still not safe enough. Talk to your advisor.",
                        "دي أفضل خطة لقيتها، لكنها لسه مش آمنة كفاية. كلّم المستشار."))
    if loan:
        out.append(Fact("plan.loan_only", f"A loan alone would cost EGP {n(loan['total_cost'])}, and the chance of running out of cash would be {pct(loan['shortfall_risk'])}.",
                        f"القرض لوحده كان هيكلف {n(loan['total_cost'])} جنيه، واحتمال إن الكاش يخلص معاه {pct(loan['shortfall_risk'])}."))
    risks = [_case_risk(r, c) for c in ("optimistic", "expected", "pessimistic")]
    if None not in risks:
        good, normal, bad = map(pct, risks)
        out.append(Fact("plan.cases", f"The chance of running out of cash with the rescue plan is {good} if people respond better than we expect, {normal} if they respond as we expect, "
                        f"and {bad} if nobody agrees.",
                        f"احتمال إن الكاش يخلص مع خطة الإنقاذ: {good} لو الناس استجابت أحسن من المتوقع، و{normal} لو استجابت زي المتوقع، و{bad} لو محدش وافق.", needs=("plan.fallback",)))
    fallback = _fallback(r.get("fallback_if_nobody_agrees", {}))
    if fallback:
        out.append(fallback)
    if sell:
        out.append(Fact("plan.factoring_only", f"Only selling invoices, without asking anyone else, would cost EGP {n(sell['total_cost'])}, and the chance of running out of cash would be {pct(sell['shortfall_risk'])}.",
                        f"بيع الفواتير لوحده، من غير ما تطلب حاجة من حد تاني، كان هيكلف {n(sell['total_cost'])} جنيه، واحتمال إن الكاش يخلص معاه {pct(sell['shortfall_risk'])}."))
    b = r.get("plan_b_if_suppliers_refuse")
    if b:
        out.append(Fact("plan.b", f"If suppliers refuse, plan B costs EGP {n(b['total_cost'])}, and the chance of running out of cash is {pct(b['shortfall_risk'])}.",
                        f"لو الموردين رفضوا، الخطة البديلة تكلفتها {n(b['total_cost'])} جنيه، واحتمال إن الكاش يخلص معاها {pct(b['shortfall_risk'])}."))
    return out


def _what_if(r: dict) -> list[Fact]:
    a = r["after"]
    return [Fact("idea.result", f"Your idea costs EGP {n(a['total_cost'])}. The lowest balance becomes EGP {n(a['lowest_balance'])}, and the chance of running out of cash becomes {pct(a['shortfall_risk'])}.",
                 f"فكرتك تكلفتها {n(a['total_cost'])} جنيه. أقل رصيد هيبقى {n(a['lowest_balance'])} جنيه، واحتمال إن الكاش يخلص {pct(a['shortfall_risk'])}.",
                 needs=("idea.before",)),
            Fact("idea.before", f"Without it, the lowest balance is EGP {n(r['before']['lowest_balance'])}.", f"من غيرها، أقل رصيد {n(r['before']['lowest_balance'])} جنيه.")]


def _score(r: dict) -> list[Fact]:
    by_points = sorted(r["factors"], key=lambda f: f["points"])
    weak, strong = by_points[:2], by_points[::-1][:2]
    return [
        Fact("score.value", f"Your readiness score is {r['score']} out of {r['out_of']} (grade {r['grade']}).", f"تقييمك {r['score']} من {r['out_of']} (درجة {r['grade']})."),
        Fact("score.weak", "What lowers it most: " + "; ".join(f["why"] for f in weak) + ".", "أكتر حاجتين مقللينه: " + " و".join(FACTORS_AR[f["factor"]] for f in weak) + "."),
        Fact("score.strong", "What helps it most: " + "; ".join(f["why"] for f in strong) + ".", "أكتر حاجتين بيرفعوه: " + " و".join(FACTORS_AR[f["factor"]] for f in strong) + "."),
        Fact("score.meaning", "It is a readiness score with weights chosen by our team, not a credit rating.", "ده تقييم استعداد بأوزان اختارها فريقنا، مش تصنيف ائتماني رسمي."),
    ]


def _financing(r: dict) -> list[Fact]:
    out = []
    for k, o in enumerate((o for o in r["options"] if o["eligible"]), start=1):
        out.append(Fact(f"finance.{k}", f"{o['provider']}: EGP {n(o['funds_unlocked'])} for a total cost of EGP {n(o['total_cost'])}, or {pct(o['yearly_rate'])} a year.",
                        f"{o['provider']}: {n(o['funds_unlocked'])} جنيه بتكلفة {n(o['total_cost'])} جنيه، يعني {pct(o['yearly_rate'])} في السنة.", needs=("finance.sandbox",)))
    if not out:
        out.append(Fact("finance.none", "No financing is available right now.", "مفيش تمويل متاح دلوقتي."))
    return out + [Fact("finance.sandbox", "These lenders are fictional and used for the demo.", "شركات التمويل دي تجريبية ومش حقيقية.")]


def _tax(r: dict) -> list[Fact]:
    if r["below_threshold"]:
        return [Fact("tax.status", f"Your yearly turnover looks under the simplified tax limit. {r['detail']}.",
                     "مبيعاتك السنوية شكلها أقل من حد النظام الضريبي المبسط. ده مؤشر بس، راجع محاسبك.")]
    return [Fact("tax.status", f"Your yearly turnover looks above the simplified tax limit. {r['detail']}.",
                 "مبيعاتك السنوية شكلها أعلى من حد النظام الضريبي المبسط. ده مؤشر بس، راجع محاسبك.")]


def _status(r: dict) -> list[Fact]:
    """The only place that may say approved or rejected: these counts come from the database."""
    if not any(r.values()):
        return [Fact("status.messages", "Nothing has been prepared, approved or rejected yet.", "لسه مفيش حاجة اتجهزت أو اتوافق عليها أو اترفضت.")]
    out = [Fact("status.messages", f"Messages: {r['messages_waiting']} waiting for the owner, {r['messages_approved']} approved, {r['messages_rejected']} rejected.",
                f"الرسايل: {r['messages_waiting']} مستنية موافقة صاحب الشغل، و{r['messages_approved']} اتوافق عليها، و{r['messages_rejected']} اترفضت."),
           Fact("status.nothing_sent", "Approved messages go to a test outbox. Nothing has been sent to a real customer.",
                "الرسايل اللي بيتوافق عليها بتروح لصندوق تجريبي. مفيش حاجة اتبعتت لعميل حقيقي."),
           Fact("status.financing", f"Financing applications: {r['financing_waiting_advisor']} waiting for the advisor, {r['financing_waiting_owner']} waiting for the owner, "
                f"{r['financing_approved']} approved in the test system, {r['financing_rejected']} rejected.",
                f"طلبات التمويل: {r['financing_waiting_advisor']} مستنية المستشار، و{r['financing_waiting_owner']} مستنية صاحب الشغل، "
                f"و{r['financing_approved']} اتوافق عليها في النظام التجريبي، و{r['financing_rejected']} اترفضت.")]
    return out


def _drafted(kind: str, en: str, ar: str) -> Callable[[dict], list[Fact]]:
    def build(r: dict) -> list[Fact]:
        count = r.get("messages_drafted", r.get("drafted", 0))
        if not count:
            return []
        return [Fact(f"draft.{kind}", f"I prepared {en} ({count}). They wait for your decision.", f"جهّزت {ar} ({count})، ومستني قرارك.")]
    return build


BUILDERS: dict[str, Callable[[dict], list[Fact]]] = {
    "get_cash_forecast": _forecast, "get_late_payers": _late, "build_rescue_plan": _rescue, "simulate_what_if": _what_if, "explain_score": _score,
    "compare_financing": _financing, "check_tax_threshold": _tax, "get_approval_status": _status,
    "draft_payment_reminders": _drafted("reminders", "payment reminders", "رسايل تذكير بالدفع"),
    "draft_supplier_request": _drafted("supplier", "supplier requests", "رسالة للموردين"),
    "draft_early_payment_offer": _drafted("discount", "early-payment offers", "عروض خصم للدفع المبكر"),
    "draft_financing_application": _drafted("financing", "financing applications", "طلب تمويل"),
}


def facts_from(tool: str, result: dict) -> list[Fact]:
    return [Fact(f.id, f.en, f.ar, tool, f.needs) for f in BUILDERS[tool](result)]


def compose(ids: list[str], facts: dict[str, Fact], limit: int = 12) -> list[Fact]:
    """The chosen facts in order, each followed by the facts it must be shown with."""
    chosen: list[Fact] = []

    def add(fact_id: str, later: set[str]) -> None:
        fact = facts.get(fact_id)
        if fact and fact not in chosen:
            chosen.append(fact)
            for need in fact.needs:
                if need not in later:
                    add(need, later)
    for k, fact_id in enumerate(ids):
        if len(chosen) < limit:  # a shared companion ("these lenders are fictional") is shown once, after the last fact that needs it
            add(fact_id, {need for i in ids[k + 1:] if i in facts for need in facts[i].needs})
    return chosen
