"""Draws the README charts from the bundled synthetic business into docs/images/.

    pip install matplotlib
    python scripts/make_charts.py
"""
from __future__ import annotations

import os
import sys
import warnings
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["MICROFLOW_SKIP_DOTENV"] = "1"
warnings.filterwarnings("ignore")

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from backend.analysis import rescue_plan, sample_analysis  # noqa: E402

OUT = ROOT / "docs" / "images"
BLUE, RED, GREY = "#257de0", "#ec4647", "#b9bdc3"
INK, SOFT = "#191919", "#666666"
plt.rcParams.update({"font.family": ["Inter", "DejaVu Sans"], "font.size": 12, "axes.edgecolor": "#d9d9d9", "text.color": INK,
                     "axes.labelcolor": SOFT, "xtick.color": SOFT, "ytick.color": SOFT, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.spines.left": False, "figure.dpi": 100, "savefig.dpi": 200})


def save(fig, name: str, title: str, subtitle: str) -> None:
    fig.text(0.03, 0.955, title, fontsize=17, fontweight="bold", va="top")
    fig.text(0.03, 0.955 - 0.38 / fig.get_figheight(), subtitle, fontsize=11.5, color=SOFT, va="top")
    fig.savefig(OUT / name, facecolor="white")
    plt.close(fig)


def cash_path(p: dict) -> None:
    weeks = [date.fromisoformat(w) for w in p["weeks"]]
    before, plan = p["before"], p["plan"]
    fig, ax = plt.subplots(figsize=(10, 5.4))
    fig.subplots_adjust(left=0.09, right=0.84, top=0.78, bottom=0.10)
    k = 1000
    ax.fill_between(weeks, [x / k for x in plan["p10"]], [x / k for x in plan["p90"]], color=BLUE, alpha=0.13, lw=0)
    ax.axhline(0, color=INK, lw=1)
    ax.plot(weeks, [x / k for x in before["expected_path"]], color=RED, lw=2.4)
    ax.plot(weeks, [x / k for x in plan["expected_path"]], color=BLUE, lw=2.4)
    for case, color in ((before, RED), (plan, BLUE)):
        i = case["lowest_week"] - 1
        y = case["expected_path"][i] / k
        ax.plot(weeks[i], y, "o", ms=9, color=color, mec="white", mew=2)
        ax.annotate(f"Lowest: {y:+,.0f}k", (weeks[i], y), xytext=(10, -14) if color == RED else (22, -5), textcoords="offset points", fontsize=11, color=INK)
    ends = [before["expected_path"][-1] / k, plan["expected_path"][-1] / k]
    gap = 0.07 * (ax.get_ylim()[1] - ax.get_ylim()[0])
    if abs(ends[1] - ends[0]) < gap:
        mid = sum(ends) / 2
        ends = [mid - gap / 2, mid + gap / 2] if ends[0] <= ends[1] else [mid + gap / 2, mid - gap / 2]
    for label, y, color in (("Do nothing", ends[0], RED), ("Rescue plan", ends[1], BLUE)):
        ax.annotate("●", (1.015, y), xycoords=("axes fraction", "data"), color=color, va="center", fontsize=11)
        ax.annotate(label, (1.045, y), xycoords=("axes fraction", "data"), va="center", fontsize=12, fontweight="bold")
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%d %b"))
    ax.xaxis.set_major_locator(matplotlib.dates.DayLocator(interval=14))
    ax.set_xticks(weeks[::2])
    ax.set_ylim(bottom=-190)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:,.0f}")
    ax.set_ylabel("Bank balance, thousand EGP")
    ax.grid(axis="y", color="#ececec", lw=1)
    ax.tick_params(length=0)
    ax.set_axisbelow(True)
    save(fig, "cash_before_after.png", "With the plan, the expected balance stays above zero",
         f"Synthetic business. Shaded: 80% of {p['simulations']:,} simulations of when customers pay.")


def cost(p: dict) -> None:
    by, f = {a["name"]: a for a in p["alternatives"]}, p["fallback"]
    plan, safe = by["Rescue plan"], [a for a in p["alternatives"] if a["meets_target"] and a["name"] != "Rescue plan"]
    rows = [("Only a loan", by["Loan only"]), ("Rescue plan, nobody\nagrees, then the fallback", f), ("Only selling invoices", by["Factoring only"]),
            ("Rescue plan, people\nrespond as we expect", plan)]
    fig, ax = plt.subplots(figsize=(10, 4.6))
    fig.subplots_adjust(left=0.26, right=0.95, top=0.76, bottom=0.05)
    for i, (_, a) in enumerate(rows):
        ax.barh(i, a["total_cost"], height=0.55, color=BLUE if a is plan or a is f else GREY)
        ax.text(a["total_cost"], i, f"  EGP {a['total_cost']:,.0f},  risk {a['shortfall_risk']:.0%}", va="center", fontsize=11.5)
    ax.set_yticks(range(len(rows)), [r[0] for r in rows], fontsize=12, color=INK)
    ax.invert_yaxis()
    ax.set_xlim(0, by["Loan only"]["total_cost"] * 1.4)
    ax.set_xticks([])
    ax.spines["bottom"].set_visible(False)
    ax.tick_params(length=0)
    save(fig, "cost_comparison.png", f"EGP {plan['total_cost']:,.0f} if people agree, instead of EGP {min(a['total_cost'] for a in safe):,.0f}",
         "Total cost of each safe way out. Risk = chance that the balance goes below zero within 13 weeks.")


def three_cases(p: dict) -> None:
    risk = {c["case"]: next(o["shortfall_risk"] for o in c["options"] if o["name"] == "Rescue plan") for c in p["cases"]}
    f = p["fallback"]
    rows = [("People respond better\nthan we expect", risk["optimistic"]), ("People respond\nas we expect", risk["expected"]),
            ("Nobody agrees", risk["pessimistic"]), ("Nobody agrees, and the\nowner uses the fallback", f["shortfall_risk"])]
    fig, ax = plt.subplots(figsize=(10, 4.3))
    fig.subplots_adjust(left=0.27, right=0.93, top=0.74, bottom=0.06)
    for i, (_, v) in enumerate(rows):
        ax.barh(i, v, height=0.55, color=BLUE if v <= p["risk_target"] + 1e-9 else GREY)
        ax.text(p["risk_target"] if v < p["risk_target"] else v, i, f"  {v:.0%}", va="center", fontsize=12)
    ax.axvline(p["risk_target"], color=INK, lw=1, ls=(0, (4, 3)))
    ax.text(p["risk_target"], -0.55, " our limit: 10%", fontsize=11, color=SOFT)
    ax.set_yticks(range(len(rows)), [r[0] for r in rows], fontsize=12, color=INK)
    ax.invert_yaxis()
    ax.set_xlim(0, 0.6)
    ax.set_xticks([])
    ax.spines["bottom"].set_visible(False)
    ax.tick_params(length=0)
    save(fig, "if_people_say_no.png", "The plan depends on people, so it comes with a fallback", "Chance of running out of cash within 13 weeks, with the rescue plan. The cases are our assumptions.")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    plan = rescue_plan(sample_analysis())
    cash_path(plan)
    cost(plan)
    three_cases(plan)
    print("Charts written to docs/images")
