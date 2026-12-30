"""The agent's toolbox. Every tool is a tested calculation or a draft that waits for the owner.

There is deliberately no tool that approves, sends or pays. The model cannot misuse what it does not have.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from .. import ai_engine, copilot
from ..analysis import rescue_plan
from ..config import POLICY
from ..rescue import simulate_what_if
from . import messages


@dataclass
class AgentContext:
    """What one agent run may see: a single business, already checked by the API's access control."""
    analysis: dict
    business: str
    drafts: list[dict] = field(default_factory=list)
    status: dict[str, int] = field(default_factory=dict)  # counts of decisions, read from the database by the API

    def customers(self) -> list[str]:
        return [i["buyer_name"] for i in self.analysis["invoices"]]

    def invoice_numbers(self) -> list[str]:
        return [i["invoice_number"] for i in self.analysis["invoices"]]


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    parameters: dict
    run: Callable[[AgentContext, dict], Any]
    effect: str = "read"  # "read" calculates, "draft" prepares something for the owner's inbox

    def as_openai(self) -> dict:
        return {"type": "function", "function": {"name": self.name, "description": self.description, "parameters": self.parameters}}


def _object(required: tuple[str, ...] = (), **props: dict) -> dict:
    return {"type": "object", "properties": props, "required": list(required), "additionalProperties": False}


# -- read tools ---------------------------------------------------------------------
def _forecast(ctx: AgentContext, _: dict) -> dict:
    f = ctx.analysis["forecast"]
    negative = next((r for r in f["scenarios"]["base"] if r["closing_balance"] < 0), None)
    return {
        "currency": "EGP", "start_balance": f["start_balance"], "lowest_balance": f["min_balance_base"],
        "lowest_balance_if_customers_pay_3_weeks_later": f["min_balance_stress"], "seven_day_buffer": f["cash_buffer_target"],
        "first_negative_week": negative and {"week": negative["week"], "starting": negative["week_start"], "balance": negative["closing_balance"]},
        "closing_balance_by_week": {f"week {r['week']}": round(r["closing_balance"]) for r in f["scenarios"]["base"]},
    }


def _late(ctx: AgentContext, args: dict) -> dict:
    as_of = ctx.analysis["as_of"]
    rows = sorted(ctx.analysis["open"], key=lambda i: -i["predicted_delay_days"])[: args.get("limit", 5)]
    return {
        "open_invoices": len(ctx.analysis["open"]), "total_owed": round(sum(i["amount"] for i in ctx.analysis["open"])),
        "error_band_days_80_percent": ai_engine.uncertainty()["interval_80_days"],
        "slowest": [{"invoice": i["invoice_number"], "customer": i["buyer_name"], "amount": round(i["amount"]),
                     "due": i["due_date"].isoformat(), "days_overdue_today": max(0, (as_of - i["due_date"]).days),
                     "predicted_days_late": i["predicted_delay_days"], "expected_payment": i["expected_collection_date"].isoformat()}
                    for i in rows],
    }


def _rescue(ctx: AgentContext, _: dict) -> dict:
    p = rescue_plan(ctx.analysis)
    brief = ("name", "total_cost", "borrowed", "lowest_balance", "lowest_week", "shortfall_risk", "yearly_rate", "meets_target")
    keep = ("type", "cost", "amount", "share", "weeks", "weekly_amount", "buyer_name", "provider", "invoice_numbers", "yearly_rate",
            "monthly_payment", "months", "discount_rate", "pay_within_days", "needs")
    out = {
        "needed": p["needed"], "risk_target": p["risk_target"], "plans_compared": p["plans_tried"],
        "plan": {k: p["plan"].get(k) for k in brief}, "actions": [{k: a[k] for k in keep if k in a} for a in p["actions"]],
        "alternatives": [{k: a.get(k) for k in brief} for a in p["alternatives"]],
        "if_people_say_no": p.get("sensitivity", []), "assumptions": p["assumptions"],
        "cases": [{"case": c["case"], **c["behaviour"], "options": [{k: o[k] for k in ("name", "total_cost", "lowest_balance", "shortfall_risk", "meets_target")}
                                                                    for o in c["options"]]} for c in p.get("cases", [])],
        "fallback_if_nobody_agrees": {k: v for k, v in p.get("fallback", {}).items() if k != "expected_path"},
    }
    if p.get("plan_b"):
        b = p["plan_b"]
        out["plan_b_if_suppliers_refuse"] = {**{k: b.get(k) for k in brief}, "actions": [{k: a[k] for k in keep if k in a} for a in b["actions"]]}
    return out


def _what_if(ctx: AgentContext, args: dict) -> dict:
    r = simulate_what_if(ctx.analysis, copilot.OFFERS, ai_engine.uncertainty(), remind=args.get("send_reminders", False),
                         supplier_share=args.get("supplier_share", 0.0), factor_invoices=args.get("factor_invoices"),
                         discount_invoices=args.get("discount_invoices"), loan=args.get("loan_amount", 0.0))
    brief = ("total_cost", "borrowed", "lowest_balance", "lowest_week", "shortfall_risk", "yearly_rate")
    return {side: {k: r[side].get(k) for k in brief} for side in ("before", "after")}


def _score(ctx: AgentContext, _: dict) -> dict:
    c = ctx.analysis["credit"]
    return {"score": c["score"], "out_of": 100, "grade": c["grade"], "advisor_review_below": 60,
            "strengths": c["top_strengths"], "weaknesses": c["top_risks"],
            "factors": [{"factor": b["factor"], "points": b["sub_score"], "weight": b["weight"], "why": b["explanation"]} for b in c["breakdown"]],
            "note": "Explainable readiness score with weights chosen by the team; not validated against real defaults."}


def _financing(ctx: AgentContext, _: dict) -> dict:
    keep = ("provider", "product", "eligible", "reason", "funds_unlocked", "total_cost", "yearly_rate", "monthly_payment", "covers_need")
    return {"need": ctx.analysis["financing"]["need"], "options": [{k: o[k] for k in keep if k in o} for o in ctx.analysis["financing"]["options"]],
            "note": "Sandbox providers with fictional terms."}


def _tax(ctx: AgentContext, _: dict) -> dict:
    c = next(x for x in ctx.analysis["credit"]["policy_checks"] if x["check"] == "simplified_tax_regime_indicator")
    return {"below_threshold": c["passed"], "detail": c["detail"]}


STATUS_KEYS = ("messages_waiting", "messages_approved", "messages_rejected", "financing_waiting_advisor", "financing_waiting_owner",
               "financing_approved", "financing_rejected")


def _approval_status(ctx: AgentContext, _: dict) -> dict:
    return {k: ctx.status.get(k, 0) for k in STATUS_KEYS}


# -- draft tools --------------------------------------------------------------------
def _find(ctx: AgentContext, numbers: list[str]) -> list[dict]:
    by_no = {i["invoice_number"]: i for i in ctx.analysis["open"]}
    unknown = [n for n in numbers if n not in by_no]
    if unknown:
        raise ValueError(f"Not an open invoice: {', '.join(unknown)}")
    return [by_no[n] for n in dict.fromkeys(numbers)]


def _draft_reminders(ctx: AgentContext, args: dict) -> dict:
    lang = args.get("language", "ar")
    by_customer: dict[str, list[dict]] = {}
    for inv in sorted(_find(ctx, args["invoices"]), key=lambda i: i["due_date"]):
        by_customer.setdefault(inv["buyer_name"], []).append(inv)
    for customer, invoices in by_customer.items():
        ctx.drafts.append({"kind": "payment_reminder", "key": ",".join(i["invoice_number"] for i in invoices), "title": f"Reminder to {customer}",
                           "amount": round(sum(i["amount"] for i in invoices), 2),
                           "message": messages.reminder(invoices, ctx.business, ctx.analysis["as_of"], lang)})
    return {"messages_drafted": len(by_customer), "invoices": len(args["invoices"]), "language": lang, "status": "waiting for the owner"}


def _draft_supplier(ctx: AgentContext, args: dict) -> dict:
    ctx.drafts.append({"kind": "supplier_terms_request", "key": f"{args['share']}/{args['weeks']}", "title": "Request to suppliers",
                       "amount": None, "message": messages.supplier_request(ctx.business, args["share"], args["weeks"], args.get("language", "ar"))})
    return {"drafted": 1, "status": "waiting for the owner"}


def _draft_discount(ctx: AgentContext, args: dict) -> dict:
    cfg = POLICY["rescue"]
    for inv in _find(ctx, args["invoices"]):
        ctx.drafts.append({"kind": "early_payment_offer", "key": inv["invoice_number"], "title": f"Early-payment offer to {inv['buyer_name']}",
                           "amount": inv["amount"],
                           "message": messages.discount_offer(inv, ctx.business, cfg["discount_rate"], cfg["discount_days"], args.get("language", "ar"))})
    return {"drafted": len(args["invoices"]), "discount_rate": cfg["discount_rate"], "status": "waiting for the owner"}


def _draft_financing(ctx: AgentContext, args: dict) -> dict:
    """Only the financing step of the calculated rescue plan can be drafted: the model cannot choose its own amount."""
    p = rescue_plan(ctx.analysis)
    source = p.get("plan_b", {}).get("actions", []) if args.get("plan") == "plan_b" else p["actions"]
    step = next((a for a in source if a["type"] in ("factor_invoices", "take_loan")), None)
    if step is None:
        return {"drafted": 0, "reason": "The plan does not need financing"}
    ctx.drafts.append({"kind": "financing_application", "key": step["offer_id"] + "/" + ",".join(step.get("invoice_numbers", [])),
                       "title": f"{step['product'].replace('_', ' ').capitalize()} with {step['provider']}", "amount": step["amount"], "message": "", "step": step})
    review = ctx.analysis["credit"]["score"] < 60
    return {"drafted": 1, "amount": step["amount"], "cost": step["cost"], "yearly_rate": step["yearly_rate"],
            "status": "waiting for an advisor, then the owner" if review else "waiting for the owner"}


_LANG = {"type": "string", "enum": ["ar", "en"], "description": "Message language; Egyptian Arabic by default"}
_INVOICES = {"type": "array", "items": {"type": "string"}, "maxItems": 30, "description": "Open invoice numbers, e.g. ANB-2026-0066"}

TOOLS: dict[str, Tool] = {t.name: t for t in (
    Tool("get_cash_forecast", "13-week cash forecast: lowest balance, first negative week, weekly balances.", _object(), _forecast),
    Tool("get_late_payers", "Open invoices ranked by how late the model expects them to be paid.",
         _object(limit={"type": "integer", "minimum": 1, "maximum": 20}), _late),
    Tool("build_rescue_plan", "Cheapest combination of reminders, supplier terms, discounts, factoring and loan that keeps cash positive, "
         "with its risk, alternatives, plan B, and what happens if people respond well, as expected, or refuse. "
         "Also the last safe date to decide on a loan.", _object(), _rescue),
    Tool("simulate_what_if", "Test an idea before doing it: cost, lowest balance and shortfall risk before and after.",
         _object(send_reminders={"type": "boolean"}, supplier_share={"type": "number", "minimum": 0, "maximum": 0.2},
                 factor_invoices=_INVOICES, discount_invoices=_INVOICES, loan_amount={"type": "number", "minimum": 0, "maximum": 5_000_000}), _what_if),
    Tool("explain_score", "The readiness score with the reason behind every factor.", _object(), _score),
    Tool("compare_financing", "Financing options with total fee and yearly rate.", _object(), _financing),
    Tool("check_tax_threshold", "Whether yearly turnover is under the simplified tax threshold.", _object(), _tax),
    Tool("get_approval_status", "What was approved, rejected or is still waiting. Use it for any question about whether something was sent, "
         "approved or paid.", _object(), _approval_status),
    Tool("draft_payment_reminders", "Write polite reminders for chosen invoices. The owner must approve them.",
         _object(("invoices",), invoices=_INVOICES, language=_LANG), _draft_reminders, "draft"),
    Tool("draft_supplier_request", "Write a request to suppliers for later payment of part of each bill. The owner must approve it.",
         _object(("share", "weeks"), share={"type": "number", "minimum": 0.01, "maximum": 0.2},
                 weeks={"type": "integer", "minimum": 1, "maximum": 4}, language=_LANG), _draft_supplier, "draft"),
    Tool("draft_early_payment_offer", "Write a small discount offer for early payment. The owner must approve it.",
         _object(("invoices",), invoices=_INVOICES, language=_LANG), _draft_discount, "draft"),
    Tool("draft_financing_application", "Prepare the financing step of the rescue plan. An advisor and the owner must approve it.",
         _object(plan={"type": "string", "enum": ["recommended", "plan_b"]}), _draft_financing, "draft"),
)}
READ_TOOLS = [t for t in TOOLS.values() if t.effect == "read"]
