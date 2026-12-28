---
name: troubleshoot
description: Finds out why MicroFlow AI is not working, locally or on Huawei Cloud, and proposes one fix. Use for errors, failed health checks, an agent that only uses the offline planner, login problems or wrong numbers.
---

# Troubleshoot

Work from the outside in and stop at the first broken layer.

| Check | Command | If it fails |
|---|---|---|
| API is up | `GET /api/health` | Read the API log; look for a missing environment variable |
| Services | `GET /api/platform` | Compare "running_now" with the expected service |
| Language model | `python scripts/check_llm.py` | HTTP 401: key. HTTP 404: model name. Unreachable: network or region |
| Calculations | `python -m pytest -q` | Fix the failing test before anything else |
| Agent | `python scripts/evaluate_agent.py` | Read `evidence/agent_eval.json`, field `checks` |
| Audit trail | Sign in as auditor, "Verify hash chain integrity" | Stop. Do not change the table. Tell the user which entry is broken |

## Rules

- Read logs, never print secrets or customer data from them.
- The agent switches to the offline planner on purpose when the model fails. That is a safe state, not an outage.
- Propose one fix, explain it in two sentences, and wait for a yes before changing a server.
