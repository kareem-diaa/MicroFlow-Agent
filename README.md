# MicroFlow AI

**An AI agent that tells a small business it will run out of cash weeks before it happens, and prepares the cheapest way out.**

Huawei ICT Competition 2026–2027 · Innovation Competition · Topic 1: AI applications powered by Huawei Cloud
Elsewedy University of Technology (SUT), Egypt

![Cash before and after the plan](docs/images/cash_before_after.png)

## The problem

Mona sells bakery supplies in Cairo. She has good customers, but hotels and hospitals pay her weeks late, and salaries do not wait. She finds out on the day the money is missing, and then the only quick answer is an expensive loan.

*Mona and her business are fictional. All data in this repository is synthetic.*

## What the agent does

| | Step | Result for the sample business |
|---|---|---|
| 1 | **Reads** what an Egyptian business already has | E-invoices, bank statements, Paymob, Excel, WhatsApp |
| 2 | **Predicts** when each customer will really pay | 6.5 days average error on unseen synthetic invoices |
| 3 | **Forecasts** cash for 13 weeks | The balance goes below zero in week 1 |
| 4 | **Compares** about 204,000 ways to fix it | Free actions first, borrowing last |
| 5 | **Drafts** the messages and the application | 5 reminders in Egyptian Arabic, 1 supplier request, 1 application |
| 6 | **Waits** for people | Nothing is sent without the owner |

## Our strongest feature: the Cash Rescue Plan

![Cost comparison](docs/images/cost_comparison.png)

The cheapest single way out for Mona is selling invoices for EGP 19,175; a loan costs EGP 26,706. The agent reaches the same safety target for **EGP 1,980**: it reminds customers about 18 invoices, asks suppliers for two more weeks on 20% of each bill, and sells one invoice to a factoring company. This needs people to say yes. If nobody does, the agent has a fallback with a date: decide by 9 November on a loan, for EGP 25,781 in total. [How it works](docs/RESCUE_PLAN.md)

## Huawei technology

![Architecture on Huawei Cloud](docs/images/architecture_huawei.png)

| Huawei service | Job in MicroFlow AI | Stage |
|---|---|---|
| **ModelArts Studio (MaaS)** | Language model that chooses tools and facts | Code ready, needs a key |
| **DEW (KMS)** | Protects the master encryption key | Code ready |
| **OBS** | Keeps encrypted copies of original files | Code ready |
| **DCS for Redis** | Encrypted cache | Code ready, Terraform written |
| **RDS for PostgreSQL** | Encrypted business data in AF-Cairo | Terraform written |
| **ECS and VPC** | Application server and private network | Terraform written |
| **CodeArts Agent** | Four skills and an MCP server to build and operate the system | Written |
| **LTS and Cloud Eye** | Logs and alarms | Planned |

Nothing is deployed on Huawei Cloud yet, and "written" means not yet run there. [Details and reasons](docs/HUAWEI_CLOUD.md)

## An agent you can trust with money

![Agent loop](docs/images/agent_loop.png)

- **The model plans, tested code calculates.** The model picks facts, and code writes every sentence the owner reads, so it cannot swap or invent a number.
- **It has no tool to approve, send or pay.** Below a score of 60, an advisor must review before the owner can sign.
- **Customer names and invoice numbers from your files are replaced by labels** such as "Customer 3" before a language model sees them. In questions, only words on an approved list pass.
- **It works without a model.** If MaaS fails, an offline planner uses the same tools.

**In a live test, 53 of 60 natural questions passed** with Gemini 3.5 Flash Lite, against 29 of 60 without a model. [All results and failures](docs/AGENT.md#with-a-real-model)

[Agent design](docs/AGENT.md) · [Security](docs/SECURITY.md) · [Egyptian data sources](docs/CONNECTORS.md)

## Run it

Python 3.11 or newer.

```bash
pip install -r requirements.txt
streamlit run streamlit_app.py
```

Sign in as the owner (the demo password is filled in) and press **Load the demo business**. **Today** shows the problem, **Approvals** the decisions, and **Rescue plan** the calculation. The app opens in Arabic; choose English in the side menu. [The design](docs/DESIGN.md)

**To use a real language model**, copy `.env.example` to `.env`, add `MAAS_API_KEY` or `GEMINI_API_KEY`, and check it:

```bash
python scripts/check_llm.py
```

**To check our claims:**

```bash
python -m pytest -q                    # tests
python scripts/evaluate_agent.py       # 24 questions, 14 attacks, 1 full mission
python scripts/run_sandbox_demo.py     # full run and 15 security tests, saved in evidence/
python scripts/live_test.py            # 60 natural questions to a real model; needs a key, results in evidence/live_test.json
```

## Repository

```
backend/            API, forecast, late-payment model, score, rescue plan
  agent/            language model gateway, tools, facts, privacy, agent loop, MCP server
  connectors/       Egyptian data sources
  cloud/            Huawei KMS and OBS adapters, service map
frontend/           dashboard
.codeartsdoer/      Huawei CodeArts Agent skills and MCP settings
infra/huawei/       Terraform for Huawei Cloud
data/samples/       synthetic files
scripts/            demo run, evaluation, charts, diagrams
evidence/           results of those scripts
docs/               design documents and STATUS.md; archive/ holds v0.1
tests/
```

## What is real and what is not

[STATUS.md](docs/STATUS.md) lists every claim with its stage and its evidence.

- The business, its customers and the lenders are invented. No real money or message moves.
- The late-payment model learned from simulated payment behaviour. Real ledgers are the next test.
- How people react to reminders and requests is our assumption, listed in [the plan document](docs/RESCUE_PLAN.md).
- The readiness score uses weights we chose. It is not a credit rating.

## Team

| Name | Role |
|---|---|
| Ahmed Mohamed | Team leader |
| Mostafa Abdelhamed | Team member |
| Kareem Diaa | Team member |
| Maryam Adel | Instructor |

The project began as MicroFlow AI v0.1 in October 2026 and was later shown as "MicroFlow Agent". A [video of v0.1](https://youtu.be/OxxvpkEObDQ) shows that first version.
