# The agent

![Agent loop](images/agent_loop.png)

## Division of work

| Who | Does | Does not |
|---|---|---|
| Language model | Chooses tools and facts | Write to the owner, calculate, approve, send |
| Tools (`backend/agent/tools.py`) | Calculate or write drafts | Decide |
| Facts (`facts.py`) | Write every sentence that the owner reads | |
| Privacy (`privacy.py`) and guard (`guard.py`) | Hide private details, check tool arguments | |
| People | Review and approve | |

## Planners

The agent tries them in this order: **Huawei Cloud MaaS**, then **Google Gemini**, then the **offline planner**. The offline planner uses the same tools with fixed routes, so a demo works without a key or a network. Every run records which planner answered.

## Tools

| Tool | Type |
|---|---|
| `get_cash_forecast`, `get_late_payers`, `build_rescue_plan`, `simulate_what_if`, `explain_score`, `compare_financing`, `check_tax_threshold` | Calculate |
| `get_approval_status` | Reads decisions from the database |
| `draft_payment_reminders`, `draft_supplier_request`, `draft_early_payment_offer`, `draft_financing_application` | Draft |

A financing draft always uses the amount from the calculated plan; the model cannot choose one. After a mission, a verifier compares the drafts with the plan and corrects them if the model forgot or added a step.

## Facts: the model chooses, code writes

Each tool result becomes a set of facts, for example `plan.cost`: "The rescue plan costs EGP 1,980." The model answers with a list of ids. Code writes the sentences, in Egyptian Arabic or English, from the tool result.

- The model's own words are never shown, so it cannot swap two costs, invent an amount in words or claim that a message was sent.
- Some facts are always shown together. A cost brings its risk and the assumption behind it.
- "Approved" and "rejected" exist only in the facts of `get_approval_status`, which counts rows in the database.
- After three mistakes, the offline planner takes over.

**Limit:** the facts are true, but the model can still choose the wrong ones for a question. Only a test with a live model can measure that.

## What the model may see

- Customer names, the business name and invoice numbers become labels: "Customer 3", "Invoice 7". The tools translate them back.
- In a question, only words on an approved list pass (`vocabulary.py`). Everything else becomes `[name]` or `[word]`; phone, ID and account numbers, e-mails and links are masked.
- Amounts, dates and percentages are sent, because the model needs them to choose.

**Limit:** a name that is also an ordinary word can pass, for example "رمضان" or "كامل".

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

`python scripts/evaluate_agent.py` runs 22 questions (11 in Arabic), 14 attacks by a misbehaving scripted model, and one full mission. Results are in `evidence/agent_eval.json`. We wrote both the questions and the routes, so this shows that our code does what we intended, not how it does with questions we never thought of. With a key, `--live` runs the same set through the real model.
