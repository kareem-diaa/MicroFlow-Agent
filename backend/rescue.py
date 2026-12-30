"""Cash Rescue Planner: find the cheapest way to stay solvent, and borrow only as a last resort.

The planner works on the same 13-week forecast the dashboard shows. It combines five levers:

  1. remind      ask late customers for their money                (free)
  2. supplier    ask suppliers for two more weeks on part of a bill (free, needs their agreement)
  3. discount    offer a customer a small discount to pay early    (cheap)
  4. factoring   sell selected invoices to a factoring company     (fee)
  5. loan        take a working-capital loan                       (interest)

Every combination is simulated week by week. The cheapest one that keeps a one-day cash cushion is
then stress-tested with a Monte Carlo simulation of *when customers really pay*, using the measured
errors of the delay model. A plan is recommended only if the chance of running out of cash stays
under the target in config.POLICY["rescue"].

Three of the levers need other people to agree. So every option is also calculated for three cases (optimistic,
expected, pessimistic), and the owner gets a fallback with a date: until when can he wait for answers and still be safe?

Nothing here calls a language model: these are the numbers the agent is allowed to quote.
"""
from __future__ import annotations

import itertools
import math
from datetime import date, timedelta

import numpy as np

from .config import POLICY

TREATMENTS = ("normal", "remind", "discount", "factoring")


# ---------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------
def _week(d: date, as_of: date) -> int:
    return (d - as_of).days // 7


def _add(vec: np.ndarray, week: int, value: float) -> None:
    if 0 <= week < len(vec):
        vec[week] += value


def factoring_terms(inv: dict, as_of: date, offer: dict) -> dict | None:
    """Quote for one invoice, or None when the provider would refuse it."""
    if inv.get("status") != "open" or inv["amount"] < offer["min_invoice"]:
        return None
    if inv["predicted_delay_days"] > offer["max_predicted_delay_days"]:
        return None
    days = max(15, (inv["expected_collection_date"] - as_of).days)
    advance = inv["amount"] * offer["advance_rate"]
    fee = inv["amount"] * offer["fee_per_30d"] * math.ceil(days / 30)
    return {
        "invoice_id": inv["id"],
        "invoice_number": inv["invoice_number"],
        "buyer_name": inv["buyer_name"],
        "amount": inv["amount"],
        "advance": round(advance, 2),
        "fee": round(fee, 2),
        "days_to_collection": days,
        "effective_apr": round(fee / advance * 365 / days, 4),
    }


def annualised_rate(quotes: list[dict]) -> float:
    """Blended yearly cost of a set of factored invoices, comparable with a loan rate."""
    egp_days = sum(q["advance"] * q["days_to_collection"] for q in quotes)
    return round(sum(q["fee"] for q in quotes) * 365 / egp_days, 4) if egp_days else 0.0


def loan_schedule(amount: float, annual_rate: float, months: int) -> tuple[float, float]:
    """(monthly payment, total interest) of an annuity loan."""
    if amount <= 0:
        return 0.0, 0.0
    r = annual_rate / 12
    payment = amount * r / (1 - (1 + r) ** -months)
    return payment, payment * months - amount


class RescueModel:
    """Pre-computes the cash effect of every lever, so thousands of plans can be compared quickly."""

    def __init__(self, forecast: dict, open_invoices: list[dict], as_of: date, score: float,
                 uncertainty: dict, offers: list[dict], loan_cap: float, seed: int = 2026, case: str = "expected"):
        cfg = {**POLICY["rescue"], **POLICY["rescue"]["cases"][case]}
        self.cfg, self.as_of, self.invoices = cfg, as_of, open_invoices
        rows = forecast["scenarios"]["base"]
        self.weeks = len(rows)
        self.start = forecast["start_balance"]
        self.buffer = forecast["cash_buffer_target"]
        self.cushion = self.buffer / POLICY["low_cash_buffer_days"] * cfg["min_cushion_days"]
        self.other = np.array([r["inflow_instant_payments"] + r["inflow_future_sales"] - r["outflow_fixed"]
                               - r["outflow_variable"] + r.get("approved_financing", 0.0) for r in rows])
        self.supplier_weekly = forecast.get("supplier_weekly_outflow", 0.0)
        self.factor_offer = next((o for o in offers if o["product"] == "invoice_factoring" and score >= o["min_score"]), None)
        self.loan_offer = next((o for o in offers if o["product"] == "working_capital_loan" and score >= o["min_score"]), None)
        self.loan_cap = max(0.0, loan_cap) if self.loan_offer else 0.0
        self.quotes = [factoring_terms(i, as_of, self.factor_offer) if self.factor_offer else None for i in open_invoices]
        self._sample(uncertainty, seed)
        self._precompute()

    # -- payment-timing uncertainty ------------------------------------------------
    def _sample(self, uncertainty: dict, seed: int) -> None:
        rng = np.random.default_rng(seed)
        s, n = self.cfg["simulations"], len(self.invoices)
        q = np.array(uncertainty["residual_quantiles"])
        levels = np.linspace(0, 1, len(q))
        self.residual = np.interp(rng.random((s, n)), levels, q)  # days, measured on held-out rows
        self.pays = rng.random((s, n)) < np.array([i["collection_probability"] for i in self.invoices] or [1.0])[:n]
        self.accepts = rng.random((s, n)) < self.cfg["discount_take_up"]

    def _collection_weeks(self, i: int, delay: np.ndarray) -> np.ndarray:
        """Week in which invoice i arrives, for an array of delays (days past due)."""
        due = (self.invoices[i]["due_date"] - self.as_of).days
        return np.maximum(due + np.maximum(delay, 0), 7).astype(int) // 7

    def _precompute(self) -> None:
        cfg, w = self.cfg, self.weeks
        n, s = len(self.invoices), cfg["simulations"]
        self.expected = np.zeros((n, len(TREATMENTS), w))
        self.sampled = np.zeros((n, len(TREATMENTS), s, w), dtype=np.float32)
        self.discount_cost = np.zeros(n)
        idx = np.arange(s)

        def spread(i: int, t: int, weeks: np.ndarray, cash: np.ndarray) -> None:
            ok = (weeks >= 0) & (weeks < w)
            np.add.at(self.sampled[i, t], (idx[ok], weeks[ok]), cash[ok])

        for i, inv in enumerate(self.invoices):
            amount, p, delay = inv["amount"], inv["collection_probability"], inv["predicted_delay_days"]
            sampled_delay = delay + self.residual[:, i]
            cut = 1 - cfg["reminder_delay_reduction"]
            early = cfg["discount_days"] // 7
            paid = self.pays[:, i]
            wk = int(self._collection_weeks(i, np.array([delay]))[0])
            wk_sim = self._collection_weeks(i, sampled_delay)

            _add(self.expected[i, 0], wk, amount * p)
            spread(i, 0, wk_sim, amount * paid)

            wk_r = int(self._collection_weeks(i, np.array([round(delay * cut)]))[0])
            _add(self.expected[i, 1], wk_r, amount * p)
            spread(i, 1, self._collection_weeks(i, sampled_delay * cut), amount * paid)

            take, off = cfg["discount_take_up"], cfg["discount_rate"]
            self.discount_cost[i] = take * off * amount
            _add(self.expected[i, 2], early, take * amount * (1 - off))
            _add(self.expected[i, 2], wk, (1 - take) * amount * p)
            yes = self.accepts[:, i]
            spread(i, 2, np.where(yes, early, wk_sim), np.where(yes, amount * (1 - off), amount * paid))

            quote = self.quotes[i]
            if quote:
                reserve = amount - quote["advance"] - quote["fee"]
                claw = -(quote["advance"] + quote["fee"])  # recourse: buyer never pays, owner gives the money back
                _add(self.expected[i, 3], 0, quote["advance"])
                _add(self.expected[i, 3], wk, reserve * p)
                _add(self.expected[i, 3], wk + 4, claw * (1 - p))
                self.sampled[i, 3, :, 0] += quote["advance"]
                spread(i, 3, np.where(paid, wk_sim, wk_sim + 4), np.where(paid, reserve, claw))

        self.can_remind = [inv["due_date"] < self.as_of or inv["predicted_delay_days"] >= cfg["remind_if_delay_over"]
                           for inv in self.invoices]

    # -- levers that do not touch invoices --------------------------------------------
    def _supplier_effect(self, share: float) -> np.ndarray:
        """Pay `share` of every supplier bill `supplier_extension_weeks` later, if the suppliers accept."""
        share = share if self.cfg["suppliers_accept"] else 0.0
        k = self.cfg["supplier_extension_weeks"]
        v = np.zeros(self.weeks)
        for w in range(self.weeks):
            v[w] += share * self.supplier_weekly
            _add(v, w + k, -share * self.supplier_weekly)
        return v

    def _loan_effect(self, amount: float, start: int = 0) -> tuple[np.ndarray, float, float]:
        """Cash effect, total interest and monthly payment of a loan that arrives in week `start`."""
        v = np.zeros(self.weeks)
        if amount <= 0:
            return v, 0.0, 0.0
        payment, interest = loan_schedule(amount, self.loan_offer["annual_rate"], self.loan_offer["tenor_months"])
        v[start] += amount
        for m in range(1, self.loan_offer["tenor_months"] + 1):
            _add(v, start + round(m * 30.4) // 7, -payment)
        return v, interest, payment

    # -- evaluation -----------------------------------------------------------------
    def treatments(self, plan: dict) -> np.ndarray:
        t = np.zeros(len(self.invoices), dtype=int)
        if plan.get("remind"):
            t[np.array(self.can_remind, dtype=bool)] = 1
        for i in plan.get("discount", ()):
            t[i] = 2
        for i in plan.get("factor", ()):
            t[i] = 3
        return t

    def cost(self, plan: dict) -> float:
        fees = sum(self.quotes[i]["fee"] for i in plan.get("factor", ()))
        return float(fees + sum(self.discount_cost[i] for i in plan.get("discount", ()))
                     + self._loan_effect(plan.get("loan", 0.0))[1])

    def expected_path(self, plan: dict) -> np.ndarray:
        n = len(self.invoices)
        flow = self.other + self._supplier_effect(plan.get("supplier", 0.0)) + self._loan_effect(plan.get("loan", 0.0))[0]
        if n:
            flow = flow + self.expected[np.arange(n), self.treatments(plan)].sum(axis=0)
        return self.start + np.cumsum(flow)

    def sampled_paths(self, plan: dict) -> np.ndarray:
        n = len(self.invoices)
        flow = self.other + self._supplier_effect(plan.get("supplier", 0.0)) + self._loan_effect(plan.get("loan", 0.0))[0]
        flow = np.broadcast_to(flow, (self.cfg["simulations"], self.weeks))
        if n:
            flow = flow + self.sampled[np.arange(n), self.treatments(plan)].sum(axis=0)
        return self.start + np.cumsum(flow, axis=1)

    def risk(self, plan: dict) -> float:
        return float((self.sampled_paths(plan).min(axis=1) < 0).mean())

    def is_safe(self, plan: dict) -> bool:
        return bool(self.expected_path(plan).min() >= self.cushion and self.risk(plan) <= self.cfg["max_shortfall_risk"])

    def _quick_risk(self, plan: dict, sims: int = 300) -> float:
        """Risk on the first simulations only: a fast way to skip plans that are clearly unsafe."""
        flow = self.other + self._supplier_effect(plan["supplier"]) + self._loan_effect(plan["loan"])[0]
        inflow = self.sampled[np.arange(len(self.invoices)), self.treatments(plan), :sims].sum(axis=0) if self.invoices else 0.0
        return float(((self.start + np.cumsum(np.broadcast_to(flow, (sims, self.weeks)) + inflow, axis=1)).min(axis=1) < 0).mean())

    def _smallest_loan(self, plan: dict) -> dict:
        """The search uses coarse loan sizes. Cut the loan while the plan stays safe, so its cost is not overstated."""
        step = self.cfg["loan_step"]
        while plan["loan"] > step:
            smaller = {**plan, "loan": float((math.ceil(plan["loan"] / step) - 1) * step)}
            if not self.is_safe(smaller):
                break
            plan = smaller
        return plan

    # -- search ------------------------------------------------------------------------
    def search(self, remind=(False, True), supplier=None, discounts: bool = True, factoring: bool = True,
               loans: bool = True, max_invoices: int | None = None,
               max_candidates: int | None = None) -> dict:
        """Cheapest plan that keeps the expected balance above the cushion and the risk under the target."""
        cfg = self.cfg
        # Asking for something that nobody accepts changes nothing, so those plans are left out.
        remind = remind if cfg["reminder_delay_reduction"] else (False,)
        supplier = supplier if cfg["suppliers_accept"] else (0.0,)
        discounts = discounts and cfg["discount_take_up"] > 0
        supplier = supplier if supplier is not None else (0.0, cfg["supplier_max_share"] / 2, cfg["supplier_max_share"])
        eligible = sorted((i for i, q in enumerate(self.quotes) if q), key=lambda i: self.quotes[i]["fee"])[: max_candidates or cfg["max_factoring_candidates"]]
        sets = [c for k in range((max_invoices or cfg["max_factored_invoices"]) + 1) for c in itertools.combinations(eligible, k)] if factoring else [()]
        slow = sorted((i for i, inv in enumerate(self.invoices) if inv["due_date"] >= self.as_of and inv["predicted_delay_days"] > 0),
                      key=lambda i: -self.invoices[i]["predicted_delay_days"])[:3]
        disc = [c for k in range(len(slow) + 1) for c in itertools.combinations(slow, k)] if discounts else [()]
        loan_sizes = [0.0] + ([round(self.loan_cap * f, -3) for f in (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0)]
                              if loans and self.loan_cap > 0 else [])

        n = np.arange(len(self.invoices))
        zero = np.zeros((1, self.weeks))
        overlap = np.array([[bool(set(d) & set(f)) for f in sets] for d in disc])
        tried, viable, fallback = 0, [], (-np.inf, None)
        for r, share, loan in itertools.product(remind, supplier, loan_sizes):
            base = self.expected[n, self.treatments({"remind": r})] if len(n) else zero
            fixed = self.other + self._supplier_effect(share) + self._loan_effect(loan)[0] + base.sum(axis=0)
            d_delta = np.array([sum((self.expected[i, 2] - base[i] for i in d), np.zeros(self.weeks)) for d in disc])
            f_delta = np.array([sum((self.expected[i, 3] - base[i] for i in f), np.zeros(self.weeks)) for f in sets])
            paths = self.start + np.cumsum(fixed + d_delta[:, None, :] + f_delta[None, :, :], axis=2)
            lowest = np.where(overlap, -np.inf, paths.min(axis=2))
            tried += int((~overlap).sum())
            di, fi = np.unravel_index(int(lowest.argmax()), lowest.shape)
            if lowest[di, fi] > fallback[0]:
                fallback = (float(lowest[di, fi]), {"remind": r, "supplier": share, "discount": disc[di], "factor": sets[fi], "loan": loan})
            for di, fi in zip(*np.nonzero(lowest >= self.cushion)):
                d, f = disc[di], sets[fi]
                plan = {"remind": r, "supplier": share, "discount": d, "factor": f, "loan": loan}
                viable.append((round(self.cost(plan), 2), bool(loan), len(d) + len(f), share, r, plan))
        # Cheapest first; for the same cost prefer no loan, fewer deals and less pressure on suppliers.
        viable.sort(key=lambda v: v[:5])
        best, best_risk = None, 1.1
        for k, v in enumerate(viable):
            # The cheapest plans get the full test. If none is safe, screen the rest quickly and fully test the promising ones.
            if k >= cfg["max_plans_stress_tested"] and self._quick_risk(v[5]) > min(best_risk, cfg["max_shortfall_risk"] + 0.06):
                continue
            risk = self.risk(v[5])
            if risk <= cfg["max_shortfall_risk"]:
                plan = self._smallest_loan(v[5])
                return {"plan": plan, "risk": self.risk(plan), "meets_target": True, "plans_tried": tried}
            if risk < best_risk:
                best, best_risk = v[5], risk
        plan = best or fallback[1]
        return {"plan": plan, "risk": self.risk(plan), "meets_target": False, "plans_tried": tried}


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def _describe(model: RescueModel, name: str, plan: dict, risk: float | None = None) -> dict:
    path = model.expected_path(plan)
    paths = model.sampled_paths(plan)
    quotes = [model.quotes[i] for i in plan.get("factor", ())]
    loan = plan.get("loan", 0.0)
    borrowed = sum(q["advance"] for q in quotes) + loan
    return {
        "name": name,
        "total_cost": round(model.cost(plan), 2),
        "borrowed": round(borrowed, 2),
        "lowest_balance": round(float(path.min()), 2),
        "lowest_week": int(path.argmin()) + 1,
        "shortfall_risk": round(model.risk(plan) if risk is None else risk, 4),
        "yearly_rate": annualised_rate(quotes) if quotes and not loan else (model.loan_offer["annual_rate"] if loan and not quotes else None),
        "expected_path": [round(float(x), 2) for x in path],
        "p10": [round(float(x), 2) for x in np.percentile(paths, 10, axis=0)],
        "p50": [round(float(x), 2) for x in np.percentile(paths, 50, axis=0)],
        "p90": [round(float(x), 2) for x in np.percentile(paths, 90, axis=0)],
    }


def _actions(model: RescueModel, plan: dict) -> list[dict]:
    cfg, out = model.cfg, []
    handled = set(plan.get("discount", ())) | set(plan.get("factor", ()))
    if plan.get("remind"):
        targets = [inv for i, inv in enumerate(model.invoices) if model.can_remind[i] and i not in handled]
        targets.sort(key=lambda i: (i["due_date"] >= model.as_of, -i["amount"]))
        if targets:
            out.append({"type": "send_reminders", "cost": 0.0, "invoice_ids": [t["id"] for t in targets],
                        "invoice_numbers": [t["invoice_number"] for t in targets],
                        "amount": round(sum(t["amount"] for t in targets), 2),
                        "needs": "owner approval"})
    if plan.get("supplier"):
        out.append({"type": "extend_supplier_terms", "cost": 0.0, "share": plan["supplier"],
                    "weeks": cfg["supplier_extension_weeks"],
                    "weekly_amount": round(plan["supplier"] * model.supplier_weekly, 2),
                    "needs": "owner approval, then the supplier's agreement"})
    for i in plan.get("discount", ()):
        inv = model.invoices[i]
        out.append({"type": "offer_early_payment_discount", "cost": round(float(model.discount_cost[i]), 2),
                    "invoice_ids": [inv["id"]], "invoice_numbers": [inv["invoice_number"]], "buyer_name": inv["buyer_name"],
                    "amount": inv["amount"], "discount_rate": cfg["discount_rate"], "pay_within_days": cfg["discount_days"],
                    "needs": "owner approval, then the customer's agreement"})
    quotes = [model.quotes[i] for i in plan.get("factor", ())]
    if quotes:
        o = model.factor_offer
        out.append({"type": "factor_invoices", "cost": round(sum(q["fee"] for q in quotes), 2), "offer_id": o["offer_id"],
                    "provider": o["provider"], "product": o["product"], "invoices": quotes,
                    "invoice_ids": [q["invoice_id"] for q in quotes], "invoice_numbers": [q["invoice_number"] for q in quotes],
                    "amount": round(sum(q["advance"] for q in quotes), 2), "yearly_rate": annualised_rate(quotes),
                    "needs": "advisor review if the score is low, then owner approval"})
    if plan.get("loan"):
        _, interest, payment = model._loan_effect(plan["loan"])
        o = model.loan_offer
        out.append({"type": "take_loan", "cost": round(interest, 2), "offer_id": o["offer_id"], "provider": o["provider"],
                    "product": o["product"], "amount": round(plan["loan"], 2), "monthly_payment": round(payment, 2),
                    "months": o["tenor_months"], "yearly_rate": o["annual_rate"],
                    "needs": "advisor review if the score is low, then owner approval"})
    return out


def build_model(analysis: dict, offers: list[dict], uncertainty: dict, case: str = "expected") -> RescueModel:
    loan = next((o for o in analysis["financing"]["options"] if o["product"] == "working_capital_loan"), {})
    loan_cap = min(loan.get("affordability_cap", 0.0), loan.get("score_cap", 0.0)) if loan.get("eligible") else 0.0
    # The cap for planning is the larger of the funding gap and 100k, so small loans can be compared too.
    loan_cap = min(loan_cap, max(100_000.0, 1.25 * analysis["forecast"]["funding_gap_base"]))
    return RescueModel(analysis["forecast"], analysis["open"], analysis["as_of"], analysis["credit"]["score"],
                       uncertainty, offers, loan_cap, case=case)


def behaviour(cfg: dict) -> dict:
    """The three assumptions about other people, as numbers."""
    return {"reminder_removes": cfg["reminder_delay_reduction"], "discount_accepted_by": cfg["discount_take_up"], "suppliers_accept": cfg["suppliers_accept"]}


def _case_results(models: dict[str, RescueModel], options: dict[str, dict]) -> list[dict]:
    """Every option again, for each way people may respond. The options stay the same; only the responses change."""
    out = []
    for case, model in models.items():
        rows = [{**_describe(model, name, plan), "meets_target": model.is_safe(plan)} for name, plan in options.items()]
        out.append({"case": case, "behaviour": behaviour(model.cfg), "options": rows})
    return out


def _fallback(model: RescueModel, plan: dict) -> dict:
    """What if nobody agrees? Keep what the plan already sold, sell one more invoice if needed, and take a loan later.

    `model` is the pessimistic one. The result builds on the plan, so an owner who already started it can still follow it.
    It gives the latest date on which he can decide and stay safe, and the cheapest way for that date.
    """
    if model.is_safe(plan):
        return {"needed": False}
    cfg, step, lead = model.cfg, model.cfg["loan_step"], model.cfg["loan_lead_weeks"]
    sold = tuple(plan.get("factor", ()))
    more = sorted((i for i, q in enumerate(model.quotes) if q and i not in sold), key=lambda i: model.quotes[i]["fee"])[: cfg["max_factoring_candidates"]]
    bases = []
    for extra in [(), *((i,) for i in more)]:
        base = {**plan, "factor": sold + extra, "discount": tuple(i for i in plan.get("discount", ()) if i not in extra)}
        bases.append((extra, base, model.sampled_paths(base), model.expected_path(base), model.cost(base)))
    room = model.loan_cap - plan.get("loan", 0.0)
    for start in range(model.weeks - 1, lead - 1, -1):
        found = []
        for extra, _, sampled, expected, cost in bases:
            for amount in np.arange(step, room + 1, step):
                flow, interest, payment = model._loan_effect(float(amount), start)
                path = expected + np.cumsum(flow)
                if start and path[:start].min() < model.cushion:
                    break  # the money would come too late, however large the loan
                if path.min() < model.cushion:
                    continue
                risk = float(((sampled + np.cumsum(flow)).min(axis=1) < 0).mean())
                if risk <= cfg["max_shortfall_risk"]:
                    found.append((cost + interest, len(extra), extra, float(amount), payment, risk, path))
                    break
        if found:
            cost, _, extra, amount, payment, risk, path = min(found, key=lambda f: f[:2])
            return {
                "needed": True, "found": True, "loan": amount, "monthly_payment": round(payment, 2),
                "provider": model.loan_offer["provider"], "yearly_rate": model.loan_offer["annual_rate"],
                "also_sell": [model.invoices[i]["invoice_number"] for i in extra],
                "also_sell_amount": round(sum(model.quotes[i]["advance"] for i in extra), 2),
                "borrowed": round(sum(model.quotes[i]["advance"] for i in (*sold, *extra)) + plan.get("loan", 0.0) + amount, 2),
                "decide_by": (model.as_of + timedelta(days=7 * (start - lead))).isoformat(),
                "money_by": (model.as_of + timedelta(days=7 * start)).isoformat(), "lead_weeks": lead,
                "total_cost": round(cost, 2), "shortfall_risk": round(risk, 4), "lowest_balance": round(float(path.min()), 2),
                "expected_path": [round(float(x), 2) for x in path],
            }
    return {"needed": True, "found": False}


def build_rescue_plan(analysis: dict, offers: list[dict], uncertainty: dict) -> dict:
    """The recommended plan plus like-for-like alternatives that reach the same safety target."""
    model = build_model(analysis, offers, uncertainty)
    nothing = _describe(model, "Do nothing", {})
    cfg = model.cfg
    result = {
        "as_of": model.as_of.isoformat(),
        "weeks": [(model.as_of + timedelta(days=7 * w)).isoformat() for w in range(model.weeks)],
        "cash_buffer_target": model.buffer,
        "risk_target": cfg["max_shortfall_risk"],
        "min_cushion": round(model.cushion, 2),
        "simulations": cfg["simulations"],
        "before": nothing,
        "assumptions": [
            f"In the expected case, a reminder removes {cfg['reminder_delay_reduction']:.0%} of a customer's predicted delay",
            f"In the expected case, suppliers accept {cfg['supplier_extension_weeks']} extra weeks on up to {cfg['supplier_max_share']:.0%} of each bill",
            f"In the expected case, {cfg['discount_take_up']:.0%} of customers accept {cfg['discount_rate']:.0%} off for paying within {cfg['discount_days']} days",
            "Factoring pays the advance in week 1 and the rest, minus the fee, when the customer pays; it is with recourse",
            "Risk covers when customers pay, not surprises in costs or sales",
            "The rates come from our team, not from a study. We do not know how likely each case is",
        ],
    }
    if nothing["lowest_balance"] >= 0 and nothing["shortfall_risk"] <= cfg["max_shortfall_risk"]:
        return {**result, "needed": False, "plan": {**nothing, "name": "No action needed"}, "actions": [], "meets_target": True,
                "alternatives": [nothing], "plans_tried": 1}
    found = model.search()
    chosen = {**_describe(model, "Rescue plan", found["plan"], found["risk"]), "meets_target": found["meets_target"]}
    alternatives, options = [nothing], {"Do nothing": {}}
    for name, kwargs in (("Free actions only", {"discounts": False, "factoring": False, "loans": False}),
                         ("Factoring only", {"remind": (False,), "supplier": (0.0,), "discounts": False, "loans": False,
                                             "max_invoices": 6, "max_candidates": 16}),
                         ("Loan only", {"remind": (False,), "supplier": (0.0,), "discounts": False, "factoring": False})):
        alt = model.search(**kwargs)
        options[name] = alt["plan"]
        alternatives.append({**_describe(model, name, alt["plan"], alt["risk"]), "meets_target": alt["meets_target"]})
    nothing["meets_target"] = False
    alternatives.append(chosen)
    options["Rescue plan"] = found["plan"]
    # What happens to the same plan when people say no?
    sensitivity = []
    for case, change in (("Reminders have no effect", {"remind": False}), ("Suppliers refuse", {"supplier": 0.0}),
                         ("Both fail", {"remind": False, "supplier": 0.0})):
        plan = {**found["plan"], **change}
        if plan != found["plan"]:
            sensitivity.append({"case": case, "lowest_balance": round(float(model.expected_path(plan).min()), 2),
                                "shortfall_risk": round(model.risk(plan), 4)})
    if found["plan"].get("supplier"):
        b = model.search(supplier=(0.0,))
        result["plan_b"] = {**_describe(model, "Plan B: suppliers refuse", b["plan"], b["risk"]), "meets_target": b["meets_target"],
                            "actions": _actions(model, b["plan"])}
    models = {case: model if case == "expected" else build_model(analysis, offers, uncertainty, case) for case in cfg["cases"]}
    result["cases"] = _case_results(models, options)
    result["fallback"] = _fallback(models["pessimistic"], found["plan"])
    result["sensitivity"] = sensitivity
    return {**result, "needed": True, "plan": chosen, "actions": _actions(model, found["plan"]),
            "meets_target": found["meets_target"], "alternatives": alternatives, "plans_tried": found["plans_tried"]}


def simulate_what_if(analysis: dict, offers: list[dict], uncertainty: dict, *, remind: bool = False,
                     supplier_share: float = 0.0, factor_invoices: list[str] | None = None, loan: float = 0.0,
                     discount_invoices: list[str] | None = None) -> dict:
    """Let the owner (or the agent) test an idea before doing it."""
    model = build_model(analysis, offers, uncertainty)
    index = {inv["invoice_number"]: i for i, inv in enumerate(model.invoices)}
    unknown = [x for x in [*(factor_invoices or []), *(discount_invoices or [])] if x not in index]
    if unknown:
        raise ValueError(f"Unknown open invoice: {', '.join(unknown)}")
    factor = tuple(index[x] for x in factor_invoices or [])
    refused = [model.invoices[i]["invoice_number"] for i in factor if model.quotes[i] is None]
    if refused:
        raise ValueError(f"The factoring provider would refuse: {', '.join(refused)}")
    if loan and not model.loan_offer:
        raise ValueError("No loan is available at this credit score")
    if loan > model.loan_cap:
        raise ValueError(f"Loan is above the affordable limit of EGP {model.loan_cap:,.0f}")
    plan = {"remind": remind, "supplier": min(max(supplier_share, 0.0), model.cfg["supplier_max_share"]), "factor": factor,
            "discount": tuple(index[x] for x in discount_invoices or [] if index[x] not in factor), "loan": max(loan, 0.0)}
    return {"before": _describe(model, "Do nothing", {}), "after": _describe(model, "What if", plan)}
