# MicroFlow AI on Huawei Cloud

![Target architecture](images/architecture_huawei.png)

**Nothing is deployed yet.** We build step by step: first the product, then the cloud. This page says exactly how far each part is.

| Part | Huawei Cloud service | Stage | Where |
|---|---|---|---|
| Language model | ModelArts Studio (MaaS) | Code ready, tested with a stand-in; needs a key | `backend/agent/llm.py` |
| Master key | Data Encryption Workshop (DEW/KMS) | Code ready, tested with a stand-in | `backend/cloud/keys.py` |
| Original files | Object Storage Service (OBS) | Code ready, tested with a stand-in | `backend/cloud/storage.py` |
| Cache | Distributed Cache Service (DCS) for Redis | Code ready, Terraform written | `backend/cache.py`, `infra/` |
| Database | RDS for PostgreSQL | Terraform written | `infra/huawei/terraform/main.tf` |
| Server and network | ECS and VPC | Terraform written | `infra/huawei/terraform/main.tf` |
| Operations | CodeArts Agent skills and MCP | Written | `.codeartsdoer/` |
| Logs and alarms | LTS and Cloud Eye | Planned | |

"Terraform written" means it follows the provider documentation but has never been applied.

## Why each choice

- **Region AF-Cairo (`af-north-1`)** for the database, files and keys, so stored data would stay in Egypt once we deploy. Requests to the language model do leave Egypt, see below.
- **MaaS** speaks the same chat format as other providers, so one small client serves MaaS and Gemini. Its documentation lists tool calling for `glm-5.3` in the CN-Hong Kong region. Requests leave Egypt, so customer names, the business name and invoice numbers are replaced by labels first. Amounts, dates and the approved words of a question are still sent.
- **DEW** decrypts the master key once at start-up. Every field has its own data key, so we do not call KMS for each value.
- **RDS and DCS** have no public address. Redis receives only encrypted values.

## CodeArts Agent

The `.codeartsdoer` folder is read by Huawei's coding agent.

| Skill | What it does |
|---|---|
| `provision-stack` | Creates the environment from Terraform, after a yes from the team |
| `deploy-app` | Installs or updates the application and checks it |
| `troubleshoot` | Finds the first broken layer and proposes one fix |
| `guardrails` | Refuses public databases, open SSH, unencrypted buckets and oversized resources |

`mcp/mcp_settings.json` connects CodeArts Agent to our own MCP server, so a developer can ask for the cash forecast or the rescue plan of the synthetic business from the editor. The server offers read-only tools.

## First live step: the language model

This step needs one key and no server.

1. Put `MAAS_API_KEY` in `.env`. Never commit it or paste it anywhere else.
2. `python scripts/check_llm.py` must say "Huawei Cloud MaaS: connected, tool calling works".
3. `python scripts/live_test.py`, then `--second`. The results go to `evidence/live_test_maas.json` and `live_test_second_maas.json`, next to the Gemini results.
4. Update the table above and [STATUS.md](STATUS.md) with the measured numbers.

## When we deploy

1. Fill `terraform.tfvars` (ignored by git) and run `terraform plan`.
2. Run the guardrails check on the plan.
3. Agree on the cost, then apply.
4. Follow the `deploy-app` skill, and check **Huawei Cloud** in the dashboard: "Running now" must name the Huawei services.

## Sources

- [MaaS chat API and tool calling](https://support.huaweicloud.com/intl/en-us/model-call-maas/model-call-021.html)
- [OBS SDK for Python](https://support.huaweicloud.com/intl/en-us/sdk-python-devg-obs/obs_22_0901.html)
- [Terraform provider for Huawei Cloud](https://github.com/huaweicloud/terraform-provider-huaweicloud)
