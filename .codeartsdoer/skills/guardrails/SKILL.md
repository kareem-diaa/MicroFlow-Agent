---
name: guardrails
description: Safety checks for MicroFlow AI. Checks a Terraform plan for public databases, open SSH, missing encryption and oversized resources, and lists the rules for the AI agent. Use before every terraform apply and before any change to backend/agent.
---

# Guardrails

## 1. Infrastructure

```bash
python .codeartsdoer/skills/guardrails/scripts/check_plan.py infra/huawei/terraform/plan.json
```

Exit code 0 means the plan is safe to show to the user. Any other result means stop and fix.

## 2. Agent code

A change to `backend/agent/` must keep these rules. `tests/test_agent.py` checks each of them.

1. No tool approves, sends, submits or pays. Tools either calculate or draft.
2. Every number in an answer exists in a tool result.
3. Customer and business names are replaced by labels before a request goes to a language model.
4. A question can only use read tools.
5. If the model fails or keeps inventing numbers, the offline planner answers.

## 3. Money

- Below a score of 60, an advisor reviews a financing application before the owner can sign it.
- Only the owner approves.
