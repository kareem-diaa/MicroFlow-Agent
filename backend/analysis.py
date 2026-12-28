"""One place that runs the whole calculation chain. Used by the API, the agent, the MCP server and the scripts."""
from __future__ import annotations

from datetime import timedelta
from pathlib import Path

from . import ai_engine, copilot
from .config import BASE_DIR
from .parser import parse_invoices, parse_statement
from .rescue import build_rescue_plan

SAMPLES_DIR = BASE_DIR / "data" / "samples"


def analyse_records(txns: list[dict], invoices: list[dict], approved: list[dict] | None = None) -> dict:
    """Transactions + invoices -> delays, readiness score, 13-week forecast, financing options."""
    if not txns:
        raise ValueError("Upload at least one bank statement first")
    open_preds = ai_engine.predict_delays(invoices)
    credit = ai_engine.score_business(txns, invoices, open_preds)
    as_of = max(t["txn_date"] for t in txns) + timedelta(days=1)
    metrics = credit["metrics"]
    forecast = copilot.forecast_cashflow(txns, open_preds, metrics["latest_balance"], as_of, metrics["historical_dso_days"],
                                         commitments=copilot.approved_cash_flows(approved or []))
    financing = copilot.match_financing(open_preds, credit["score"], forecast["funding_gap_base"],
                                        metrics["avg_monthly_inflow"], as_of)
    return {"invoices": invoices, "open": open_preds, "credit": credit, "forecast": forecast,
            "financing": financing, "as_of": as_of}


def rescue_plan(analysis: dict) -> dict:
    """Cached on the analysis, because the search and the simulation take about a second."""
    if "rescue" not in analysis:
        analysis["rescue"] = build_rescue_plan(analysis, copilot.OFFERS, ai_engine.uncertainty())
    return analysis["rescue"]


def sample_analysis(samples: Path = SAMPLES_DIR) -> dict:
    """The bundled synthetic business, without a database (for scripts, tests and the MCP demo)."""
    txns, invoices = [], []
    for path in sorted(samples.glob("statement_*")):
        txns += parse_statement(path.name, path.read_bytes())
    for path in [*sorted(samples.glob("invoices_*")), *sorted(samples.glob("invoice_*.pdf"))]:
        invoices += parse_invoices(path.name, path.read_bytes())
    for n, inv in enumerate(invoices, start=1):
        inv.update(id=n, buyer_ref=inv["buyer_tax_id"], status="paid" if inv["paid_date"] else "open")
    invoices.sort(key=lambda i: i["issue_date"])
    txns.sort(key=lambda t: t["txn_date"])
    return analyse_records(txns, invoices)
