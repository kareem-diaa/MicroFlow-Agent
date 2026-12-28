"""The Cash Rescue Plan on the bundled synthetic business."""
import pytest

from backend import ai_engine, copilot
from backend.analysis import rescue_plan, sample_analysis
from backend.rescue import annualised_rate, loan_schedule, simulate_what_if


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
