"""The words of the Today and Approvals screens, in Egyptian Arabic and English.

Plain words only: no database names and no finance jargon. Both languages must hold the same facts, and a test checks
that they use the same placeholders.
"""
from __future__ import annotations

from datetime import date, timedelta

MONTHS = ("يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر")

WORDS: dict[str, tuple[str, str]] = {
    # key: (Arabic, English)
    "today": ("اليوم", "Today"), "approvals": ("الموافقات", "Approvals"), "plan": ("خطة الإنقاذ", "Rescue plan"),
    "assistant": ("المساعد", "Assistant"), "more": ("المزيد", "More"), "pages": ("الصفحات", "Pages"),
    "only_english": ("الصفحة دي بالإنجليزي بس حاليًا.", ""),
    # Today: the headline
    "short_now": ("الكاش مش هيكفي الأسبوع ده. ناقصك {amount}.", "Cash will not last this week. You are {amount} short."),
    "short_later": ("الكاش هيخلص في الأسبوع اللي بيبدأ {day}. هيبقى ناقصك {amount}.",
                    "Cash runs out in the week of {day}. You will be {amount} short."),
    "thin": ("الكاش مكفي، بس بفرق بسيط.", "Cash lasts, but only just."),
    "enough": ("الكاش مكفي الـ {weeks} أسبوع الجايين.", "Cash lasts for the next {weeks} weeks."),
    "this_week": ("معاك {now}. هتدفع {out} الأسبوع ده، ومتوقع يدخلك {coming}.",
                  "You have {now}. You will pay {out} this week, and {coming} is expected to come in."),
    "bank_source": ("من كشف حساب البنك لحد {day}. بيانات تجريبية.", "From your bank statement up to {day}. Demo data."),
    # Today: the level
    "level": ("مستوى الكاش في الـ {weeks} أسبوع الجايين، لو ما عملتش حاجة", "Your cash level for the next {weeks} weeks, if you do nothing"),
    "level_after": ("مستوى الكاش في الـ {weeks} أسبوع الجايين، بالتمويل اللي اتوافق عليه بس", "Your cash level for the next {weeks} weeks, with only the financing already approved"),
    "level_key": ("بالألف جنيه في آخر كل أسبوع. الخط المتقطع هو علامة الأمان: مصاريف أسبوع، {safe}. الأحمر معناه إن الكاش خلص. محسوب يوم {day}.",
                  "In thousand EGP at the end of each week. The dashed line is the safe mark: one week of costs, {safe}. Red means cash ran out. Calculated on {day}."),
    "level_dry": ("الكاش بيخلص في {count} من {weeks} أسبوع. أقل رصيد {low} في الأسبوع اللي بيبدأ {day}.",
                  "Cash runs out in {count} of {weeks} weeks. The lowest balance is {low}, in the week of {day}."),
    # Today: the way out
    "way_out": ("الحل: خطة تكلفتها {cost}", "The way out: a plan that costs {cost}"),
    "way_out_free": ("الحل: خطة من غير تكلفة", "The way out: a plan at no cost"),
    "plan_effect": ("أقل رصيد هيبقى {low}، واحتمال إن الكاش يخلص هينزل من {before} لـ {after}، لو العملاء والموردين استجابوا زي ما متوقعين.",
                    "The lowest balance becomes {low}, and the chance of running out of cash falls from {before} to {after}, if customers and suppliers respond as we expect."),
    "plan_unsafe": ("دي أفضل خطة لقيناها، لكنها لسه مش آمنة كفاية. كلّم المستشار.", "This is the best plan we found, but it is still not safe enough. Talk to your advisor."),
    "plan_fallback": ("لو محدش وافق: {first}قرر قبل {day} تاخد قرض {loan}. ساعتها التكلفة الكلية {cost}.",
                      "If nobody agrees: {first}decide by {day} on a loan of {loan}. The total cost is then {cost}."),
    "sell_more": ("بيع فاتورة كمان الأسبوع ده، وبعدين ", "sell one more invoice this week, then "),
    "no_fallback": ("لو محدش وافق، ملقيناش حل بديل آمن. كلّم المستشار قبل ما تبدأ.", "If nobody agrees, we found no safe fallback. Talk to your advisor before you start."),
    "no_plan": ("مش محتاج تستلف ولا تأجل حاجة. هنقولك أول ما ده يتغير.", "You do not need to borrow or delay anything. We will tell you when that changes."),
    "review": ("راجع القرارات المستنياك ({count})", "Review your decisions ({count})"),
    "prepare": ("جهّز رسايل الخطة", "Prepare the plan’s messages"), "preparing": ("المساعد بيجهّز الرسايل…", "The assistant is preparing the messages…"),
    "all_decided": ("مفيش قرارات مستنياك دلوقتي.", "No decision waits for you now."),
    "see_plan": ("شوف الخطة كاملة", "See the whole plan"),
    "overdue": ("فلوس متأخرة عند العملاء: {amount}", "Late money from customers: {amount}"),
    "overdue_row": ("{amount}، أقدمها متأخرة {days} يوم", "{amount}, the oldest is {days} days late"),
    "overdue_source": ("عدد الفواتير اللي فات ميعادها {count}، يوم {day}.", "{count} invoices are past their due date, on {day}."),
    "no_overdue": ("مفيش فواتير متأخرة.", "No invoice is late."),
    # Today: no data yet
    "empty_title": ("لسه مفيش بيانات", "No data yet"),
    "empty": ("ضيف كشف حساب البنك والفواتير، وهنقولك الكاش هيكفي لحد إمتى.", "Add a bank statement and invoices, and we will tell you how long your cash will last."),
    "load_demo": ("حمّل بيانات النشاط التجريبي", "Load the demo business"), "add_files": ("ضيف ملفاتي", "Add my files"),
    "loading": ("بنقرا الملفات…", "Reading the files…"),
    "no_access": ("حسابك مش مسموح له يشوف الصفحة دي.", "Your account cannot open this page."),
    # Approvals
    "wait_you": ("قرارات مستنياك: {count}", "Decisions waiting for you: {count}"),
    "wait_nobody": ("مفيش قرارات مستنياك", "No decision waits for you"),
    "wait_other": ("قرارات مستنية حد تاني: {count}.", "Decisions waiting for someone else: {count}."),
    "rule": ("المساعد بيكتب بس. مفيش حاجة بتتبعت أو بتتوقع أو بتتدفع غير لما توافق.", "The assistant only writes. Nothing is sent, signed or paid until you approve it."),
    "rule_other": ("المساعد بيكتب بس. القرار دايمًا لإنسان.", "The assistant only writes. A person always decides."),
    "nothing_yet": ("المساعد لسه ما جهّزش حاجة.", "The assistant has not prepared anything yet."),
    "supplier": ("اطلب من الموردين وقت زيادة", "Ask suppliers for more time"),
    "if_agree": ("لو الموردين وافقوا", "If the suppliers agree"), "cost_you": ("هتكلفك", "Cost to you"),
    "later_each_week": ("هتدفعه متأخر {weeks} أسابيع، كل أسبوع", "Paid {weeks} weeks later, each week"),
    "later_each_week_2": ("هتدفعه متأخر أسبوعين، كل أسبوع", "Paid two weeks later, each week"),
    "if_refuse": ("لو رفضوا، تكلفة الخطة البديلة", "If they refuse, plan B costs"),
    "plan_source": ("من خطة الإنقاذ، محسوبة يوم {day}.", "From the rescue plan, calculated on {day}."),
    "reminders": ("رسايل تذكير بالدفع: {count}، بإجمالي {amount}", "Payment reminders: {count}, {amount} in total"),
    "offers": ("عروض خصم للدفع بدري: {count}", "Early-payment offers: {count}"),
    "written_on": ("كتبها المساعد يوم {day}", "Written by the assistant on {day}"), "read": ("اقرا الرسالة", "Read the message"),
    "approve": ("وافق", "Approve"), "reject": ("ارفض", "Reject"), "waits_owner": ("مستنية صاحب الشغل", "Waits for the owner"),
    "money": ("التمويل", "Financing"), "invoice_factoring": ("بيع فاتورة", "Sell an invoice"), "working_capital_loan": ("قرض", "Loan"),
    "with_provider": ("مع {provider}", "with {provider}"), "you_get": ("هتاخد دلوقتي", "You get now"), "total_cost": ("التكلفة الكلية", "Total cost"),
    "advisor_first": ("المستشار بيراجع الطلب ده الأول، لأن تقييم الاستعداد أقل من 60. بعد كده القرار لصاحب الشغل.",
                      "The advisor checks this first, because the readiness score is below 60. Then the owner decides."),
    "owner_next": ("القرار دلوقتي لصاحب الشغل.", "The owner decides now."),
    "support": ("أؤيد الطلب", "Support it"), "not_support": ("لا أؤيده", "Do not support it"), "approve_send": ("وافق وابعت الطلب", "Approve and send"),
    "sandbox": ("شركات التمويل دي تجريبية، والرسايل بتروح لصندوق تجريبي. مفيش فلوس بتتحرك ولا حد بيتبعتله حاجة.",
                "These lenders are fictional and messages go to a test outbox. No money moves and nobody is contacted."),
    "decided": ("قرارات اتاخدت: {count}", "Decided: {count}"),
    "sent_to_sandbox_outbox": ("اتوافق عليها، في الصندوق التجريبي", "Approved, in the test outbox"), "rejected_by_owner": ("صاحب الشغل رفضها", "Rejected by the owner"),
    "rejected_by_advisor": ("المستشار ما أيدهاش", "Not supported by the advisor"), "submitted_approved": ("شركة التمويل التجريبية وافقت", "Approved by the test lender"),
    "submitted_declined": ("شركة التمويل التجريبية رفضت", "Declined by the test lender"),
    "payment_reminder": ("تذكير: {name}", "Reminder: {name}"), "early_payment_offer": ("عرض خصم: {name}", "Early-payment offer: {name}"),
    "supplier_terms_request": ("طلب للموردين", "Request to suppliers"), "answer_ref": ("رقم الرد {ref}", "Reply number {ref}"),
}


class Words:
    """`w("review", count=3)` in the chosen language, with amounts and dates written the way people read them."""

    def __init__(self, lang: str):
        self.lang, self._at = lang, 0 if lang == "ar" else 1

    def __call__(self, key: str, **values: object) -> str:
        return WORDS[key][self._at].format(**values)

    def money(self, x: float | str) -> str:
        if not isinstance(x, (int, float)):
            return str(x)  # auditors see a range, not the amount
        number = f"{'−' if x < 0 else ''}{abs(x):,.0f}"
        # The isolate marks keep a minus sign on the left of its number inside an Arabic sentence.
        return f"\u2066{number}\u2069 جنيه" if self.lang == "ar" else f"EGP\u00a0{number}"

    def day(self, value: str | date, year: bool = True) -> str:
        d = value if isinstance(value, date) else date.fromisoformat(value[:10])
        month = MONTHS[d.month - 1] if self.lang == "ar" else d.strftime("%B")
        return f"{d.day} {month}" + (f" {d.year}" if year else "")

    def day_before(self, value: str) -> str:
        return self.day(date.fromisoformat(value[:10]) - timedelta(days=1))

    @staticmethod
    def pct(x: float) -> str:
        return f"{x:.0%}"
