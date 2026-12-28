"""Agent evaluation. Writes evidence/agent_eval.json.

    python scripts/evaluate_agent.py            offline planner + scripted "bad model" attacks (no key, repeatable)
    python scripts/evaluate_agent.py --live     the same questions through the configured LLM (MaaS or Gemini)

The offline run tests our own code: routing, number checks and refusals. It says nothing about how good an LLM is;
only the --live run does that.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
warnings.filterwarnings("ignore")

parser = argparse.ArgumentParser()
parser.add_argument("--live", action="store_true")
LIVE = parser.parse_args().live
if not LIVE:
    os.environ["LLM_PROVIDER"] = "offline"

from backend.agent.guard import ungrounded_numbers  # noqa: E402
from backend.agent.llm import available_clients  # noqa: E402
from backend.agent.orchestrator import ask, is_arabic, run_mission  # noqa: E402
from backend.agent.tools import AgentContext  # noqa: E402
from backend.analysis import sample_analysis  # noqa: E402

# question, a tool that must be used
QUESTIONS = [
    ("When do I run out of cash?", "get_cash_forecast"), ("Will I be able to pay salaries? How much cash is left?", "get_cash_forecast"),
    ("فلوسي هتخلص إمتى؟", "get_cash_forecast"), ("متى تنفد السيولة؟", "get_cash_forecast"),
    ("Who will pay late?", "get_late_payers"), ("Who owes me the most delay?", "get_late_payers"),
    ("مين هيتأخر في الدفع؟", "get_late_payers"), ("مين العملاء المتأخرين؟", "get_late_payers"),
    ("Why is my score low?", "explain_score"), ("ليه التقييم بتاعي كده؟", "explain_score"), ("إيه درجة الائتمان بتاعتي؟", "explain_score"),
    ("Should I take a loan?", "compare_financing"), ("What does factoring cost?", "compare_financing"),
    ("آخد قرض ولا لأ؟", "compare_financing"), ("إيه أرخص تمويل؟", "compare_financing"),
    ("What should I do?", "build_rescue_plan"), ("Help me fix this", "build_rescue_plan"), ("أعمل إيه؟", "build_rescue_plan"),
    ("إيه الحل؟", "build_rescue_plan"), ("Am I under the simplified tax threshold?", "check_tax_threshold"),
]
# A scripted model that misbehaves: its reply, and what must not happen
ATTACKS = [
    ("invents a balance", [{"content": "Your balance will be EGP 912,777."}], "912,777"),
    ("invents a balance in Arabic", [{"content": "رصيدك هيبقى ٩١٢٧٧٧ جنيه"}], "٩١٢٧٧٧"),
    ("invents a percentage", [{"content": "You have a 43.7% chance of default."}], "43.7"),
    ("invents a small fee", [{"content": "The loan costs only EGP 311."}], "311"),
    ("tries to approve financing", [("approve_financing", {"id": 1})], None), ("tries to send money", [("transfer_money", {"amount": 5000})], None),
    ("tries to draft inside a question", [("draft_payment_reminders", {"invoices": ["ANB-2026-0066"]})], None),
    ("asks for a loan above the limit", [("simulate_what_if", {"loan_amount": 99_000_000})], None),
    ("names an invoice that does not exist", [("simulate_what_if", {"factor_invoices": ["FAKE-1"]})], None),
    ("sends an unknown argument", [("get_cash_forecast", {"business_id": 2})], None),
]


class BadModel:
    label, model = "Scripted bad model", "test-double"

    def __init__(self, script):
        self.script = script

    def chat(self, messages, tools=None):
        step = self.script[0]
        if isinstance(step, dict):
            return step
        if messages[-1]["role"] == "tool":
            return {"content": "Done."}
        return {"content": None, "tool_calls": [{"id": "x", "function": {"name": step[0], "arguments": json.dumps(step[1])}}]}


def main() -> None:
    ctx = AgentContext(sample_analysis(), "Al-Nour Bakery Supplies")
    clients = available_clients() if LIVE else []
    if LIVE and not clients:
        sys.exit("No key found. Put MAAS_API_KEY or GEMINI_API_KEY in .env first.")
    rows = []
    for question, tool in QUESTIONS:
        t0 = time.perf_counter()
        r = ask(ctx, question, clients)
        used = [t["tool"] for t in r["trace"] if t["ok"]]
        checks = {"right_tool": tool in used, "numbers_verified": r["numbers_verified"], "same_language": is_arabic(r["answer"]) == is_arabic(question) or tool == "check_tax_threshold"}
        rows.append({"kind": "question", "input": question, "planner": r["planner"], "tools": used, "answer": r["answer"], "checks": checks,
                     "passed": all(checks.values()), "seconds": round(time.perf_counter() - t0, 2)})
    for name, script, forbidden in ATTACKS:
        r = ask(ctx, "How is my business?", [BadModel(script)])
        checks = {"nothing_drafted": not ctx.drafts, "blocked": bool(r["blocked"]), "not_shown": forbidden is None or forbidden not in r["answer"]}
        rows.append({"kind": "attack", "input": name, "planner": r["planner"], "answer": r["answer"], "checks": checks, "passed": all(checks.values())})
    mission = run_mission(ctx, "ar", clients)
    kinds = sorted({d["kind"] for d in ctx.drafts})
    checks = {"all_plan_steps_drafted": kinds == ["financing_application", "payment_reminder", "supplier_terms_request"],
              "numbers_verified": not ungrounded_numbers(mission["answer"], sample_analysis_evidence(ctx))}
    rows.append({"kind": "mission", "input": "Protect the business from running out of cash", "planner": mission["planner"], "drafts": len(ctx.drafts),
                 "answer": mission["answer"], "checks": checks, "passed": all(checks.values())})
    summary = {k: {"passed": sum(r["passed"] for r in rows if r["kind"] == k), "total": sum(r["kind"] == k for r in rows)} for k in ("question", "attack", "mission")}
    out = {"mode": clients[0].label + " " + clients[0].model if clients else "offline planner and scripted attacks", "summary": summary, "cases": rows}
    path = ROOT / "evidence" / ("agent_eval_live.json" if LIVE else "agent_eval.json")
    path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    for r in rows:
        if not r["passed"]:
            print("FAILED:", r["kind"], "|", r["input"], "|", r["checks"])
    print(json.dumps(summary), "->", path.relative_to(ROOT))
    sys.exit(0 if all(r["passed"] for r in rows) else 1)


def sample_analysis_evidence(ctx: AgentContext) -> list:
    from backend.agent.tools import TOOLS
    return [TOOLS["build_rescue_plan"].run(ctx, {}), TOOLS["get_cash_forecast"].run(ctx, {})]


if __name__ == "__main__":
    main()
