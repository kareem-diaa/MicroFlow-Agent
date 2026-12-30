"""The Cash Rescue Plan on the bundled synthetic business."""
from datetime import date, timedelta

import numpy as np
import pytest

from backend import ai_engine, copilot
from backend.analysis import rescue_plan, sample_analysis
from backend.rescue import annualised_rate, build_model, build_rescue_plan, loan_schedule, simulate_what_if


@pytest.fixture(scope="module")
def analysis():
    return sample_analysis()


def test_plan_reaches_the_target_and_is_the_cheapest_option(analysis):
    p = rescue_plan(analysis)
    assert p["needed"] and p["before"]["lowest_balance"] < 0
    assert p["plan"]["meets_target"] and p["plan"]["shortfall_risk"] <= p["risk_target"] and p["plan"]["lowest_balance"] >= p["min_cushion"]
    safe = [a for a in p["alternatives"] if a["meets_target"]]
    assert safe and all(p["plan"]["total_cost"] <= a["total_cost"] for a in safe)


def test_plan_reports_what_happens_when_people_say_no(analysis):
    p = rescue_plan(analysis)
    assert len(p["sensitivity"]) >= 3 and all(s["shortfall_risk"] >= p["plan"]["shortfall_risk"] for s in p["sensitivity"])
    assert p["plan_b"]["meets_target"] and p["plan_b"]["total_cost"] > p["plan"]["total_cost"]


def test_plan_is_repeatable(analysis):
    again = sample_analysis()
    a, b = rescue_plan(analysis), rescue_plan(again)
    assert a["plan"]["total_cost"] == b["plan"]["total_cost"] and a["plan"]["shortfall_risk"] == b["plan"]["shortfall_risk"]


def test_what_if_free_action_never_hurts(analysis):
    r = simulate_what_if(analysis, copilot.OFFERS, ai_engine.uncertainty(), remind=True, supplier_share=0.2)
    assert r["after"]["total_cost"] == 0 and r["after"]["lowest_balance"] >= r["before"]["lowest_balance"]


def test_rates_and_loan_maths():
    # 100,000 for one year at a 30,000 fee is 30% a year.
    assert annualised_rate([{"advance": 100_000, "fee": 30_000, "days_to_collection": 365}]) == pytest.approx(0.30)
    payment, interest = loan_schedule(100_000, 0.32, 6)
    assert payment * 6 == pytest.approx(100_000 + interest) and 9_000 < interest < 10_000


def test_error_band_is_measured_on_unseen_rows():
    u = ai_engine.uncertainty()
    assert u["interval_80_days"][0] < 0 < u["interval_80_days"][1] and 0.75 <= u["interval_80_measured_coverage"] <= 0.86


# -- three ways that people may respond ------------------------------------------------
def option(plan: dict, case: str, name: str) -> dict:
    return next(o for c in plan["cases"] if c["case"] == case for o in c["options"] if o["name"] == name)


def test_every_option_is_calculated_for_three_cases(analysis):
    p = rescue_plan(analysis)
    names = {a["name"] for a in p["alternatives"]}
    assert [c["case"] for c in p["cases"]] == ["optimistic", "expected", "pessimistic"]
    assert all({o["name"] for o in c["options"]} == names for c in p["cases"])
    assert option(p, "expected", "Rescue plan")["shortfall_risk"] == p["plan"]["shortfall_risk"]
    risks = [option(p, c, "Rescue plan")["shortfall_risk"] for c in ("optimistic", "expected", "pessimistic")]
    assert risks == sorted(risks) and risks[2] > p["risk_target"]


def test_options_that_need_nobody_do_not_change(analysis):
    p = rescue_plan(analysis)
    for name in ("Do nothing", "Factoring only", "Loan only"):
        assert len({(option(p, c, name)["total_cost"], option(p, c, name)["shortfall_risk"]) for c in ("optimistic", "expected", "pessimistic")}) == 1


def test_fallback_is_safe_and_its_date_is_the_last_one(analysis):
    """Rebuild the fallback by hand: safe on its date, and not safe with any loan one week later."""
    f, m = rescue_plan(analysis)["fallback"], build_model(analysis, copilot.OFFERS, ai_engine.uncertainty(), "pessimistic")
    assert f["found"] and f["shortfall_risk"] <= 0.10 and f["lowest_balance"] >= m.cushion
    plan = rescue_plan(analysis)
    sold = [n for a in plan["actions"] if a["type"] == "factor_invoices" for n in a["invoice_numbers"]] + f["also_sell"]
    base = {"factor": tuple(i for i, inv in enumerate(m.invoices) if inv["invoice_number"] in sold)}
    start = (date.fromisoformat(f["money_by"]) - m.as_of).days // 7
    assert date.fromisoformat(f["money_by"]) - date.fromisoformat(f["decide_by"]) == timedelta(weeks=f["lead_weeks"])

    def risk(amount: float, week: int) -> float:
        return float(((m.sampled_paths(base) + np.cumsum(m._loan_effect(amount, week)[0])).min(axis=1) < 0).mean())
    assert risk(f["loan"], start) == pytest.approx(f["shortfall_risk"], abs=1e-4)
    assert all(risk(amount, start + 1) > 0.10 for amount in range(5_000, int(m.loan_cap), 20_000))
    assert f["total_cost"] == pytest.approx(m.cost(base) + m._loan_effect(f["loan"])[1], abs=0.01)


def test_a_safe_plan_is_found_even_when_the_cheapest_ones_are_not(analysis):
    """The search used to stop after 400 plans and say "not safe", although a dearer safe plan existed."""
    m = build_model(analysis, copilot.OFFERS, ai_engine.uncertainty(), "pessimistic")
    found = m.search()
    assert found["meets_target"] and found["risk"] <= 0.10 and not found["plan"]["remind"] and not found["plan"]["supplier"]
    assert m.is_safe(found["plan"])


def test_a_loan_is_not_larger_than_needed(analysis):
    m = build_model(analysis, copilot.OFFERS, ai_engine.uncertainty())
    plan = m.search(remind=(False,), supplier=(0.0,), discounts=False, factoring=False)["plan"]
    assert m.is_safe(plan) and not m.is_safe({**plan, "loan": plan["loan"] - m.cfg["loan_step"]})


def test_no_loan_offer_means_no_invented_fallback(analysis):
    offers = [o for o in copilot.OFFERS if o["product"] != "working_capital_loan"]
    f = build_rescue_plan(analysis, offers, ai_engine.uncertainty())["fallback"]
    assert f == {"needed": True, "found": False}
