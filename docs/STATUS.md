# Status of every claim

30 December 2026. **Built** = runs and is tested on our laptops. **Written** = code or configuration that never ran in its real place. **Planned** = not started. Nothing runs on Huawei Cloud yet.

| Claim | Stage | Evidence |
|---|---|---|
| Cash forecast for 13 weeks | Built | `backend/ai_engine.py`, `evidence/summary.json` |
| Prediction of late payment, 6.5 days average error against 7.7 for the buyer's average | Built, synthetic data only | 739 unseen invoices, `models/delay_xgb_metrics.json` |
| Cash Rescue Plan with three cases and a dated fallback | Built | [RESCUE_PLAN.md](RESCUE_PLAN.md), `tests/` |
| Agent with 12 tools that cannot approve, send or pay | Built | `backend/agent/tools.py`, `evidence/agent_eval.json` |
| Every sentence of an answer is written by code | Built | `backend/agent/facts.py`, 80 of 80 live questions |
| Names and invoice numbers hidden before a language model | Built | 80 of 80 live questions, `tests/`. Invoice amounts, dates and approved words are sent |
| Answers with a real language model | Built, tested with Gemini on synthetic data | 53 of 60, then 18 of 20: `evidence/live_test*.json` |
| Works without a language model | Built, understands fewer questions | 29 of 60 and 7 of 20: `evidence/live_test*_offline.json` |
| Arabic and English | Built for the menu, Today, Approvals and the agent's answers | The other pages, with the Rescue plan page, are in English for now |
| Advisor review below a score of 60 | Built | `evidence/security_tests.json` |
| Encryption per field, tenant isolation, chained audit log | Built | 15 of 15 security tests |
| Public demo | Online on Streamlit Community Cloud, with the offline planner | Not on Huawei Cloud |
| E-invoice, bank file, Paymob, Excel and WhatsApp import | Built with sample files | No live connection to any provider. [CONNECTORS.md](CONNECTORS.md) |
| ModelArts Studio (MaaS), DEW (KMS), OBS, DCS adapters | Built, tested with stand-ins | [HUAWEI_CLOUD.md](HUAWEI_CLOUD.md) |
| ECS, VPC, RDS | Written | `infra/huawei/terraform/` |
| CodeArts Agent skills and MCP settings | Written | `.codeartsdoer/` |
| LTS and Cloud Eye | Planned | |
| Database migrations, HTTPS, server identity | Planned | |
| Agent memory and planning again after a refusal | Planned | |
| Test with real businesses and real payment records | Planned | No user has tested it yet |
| Partner lenders | Planned | The lenders in the app are fictional |
