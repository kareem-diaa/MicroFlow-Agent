# The agent

![Agent loop](images/agent_loop.png)

## Division of work

| Who | Does | Does not |
|---|---|---|
| Language model | Chooses tools, explains results in Egyptian Arabic or English | Calculate, approve, send |
| Tools (`backend/agent/tools.py`) | Calculate or write drafts | Decide |
| Guard (`backend/agent/guard.py`) | Hides names, checks arguments, checks numbers | |
| People | Review and approve | |

## Planners

The agent tries them in this order: **Huawei Cloud MaaS**, then **Google Gemini**, then the **offline planner**. The offline planner uses the same tools with fixed routes, so a demo works without a key or a network. Every run records which planner answered.

## Tools

| Tool | Type |
|---|---|
| `get_cash_forecast`, `get_late_payers`, `build_rescue_plan`, `simulate_what_if`, `explain_score`, `compare_financing`, `check_tax_threshold` | Calculate |
| `draft_payment_reminders`, `draft_supplier_request`, `draft_early_payment_offer`, `draft_financing_application` | Draft |

A financing draft always uses the amount from the calculated plan; the model cannot choose one. After a mission, a verifier compares the drafts with the plan and corrects them if the model forgot or added a step.

## The number check

Every number in an answer must exist in a tool result, allowing normal rounding ("about 2,000" for 1,980). It understands Arabic digits, percentages, "k", "ألف" and "million". If a number is not found, the answer goes back to the model with that number named. After three failed answers the offline planner takes over.

**Limit:** the check proves that a number is real, not that it is used in the right sentence.

## Approval path

```mermaid
flowchart LR
    D[Agent draft] --> S{Score below 60?}
    S -- yes --> A[Advisor reviews] --> O[Owner approves or rejects]
    S -- no --> O
    O --> X[Sandbox lender or outbox]
    O --> L[(Audit log)]
```

Messages go straight to the owner. Nothing real is sent: approved messages stay in a sandbox outbox and the lenders are fictional.

## Evaluation

`python scripts/evaluate_agent.py` runs 20 questions (10 in Arabic), 10 attacks by a misbehaving scripted model, and one full mission. Results are in `evidence/agent_eval.json`. We wrote both the questions and the routes, so this shows that our code does what we intended, not how it does with questions we never thought of. With a key, `--live` runs the same set through the real model.
