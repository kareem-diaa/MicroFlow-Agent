---
name: deploy-app
description: Installs or updates MicroFlow AI on the ECS server created by provision-stack, connects it to RDS, DCS, OBS, DEW and MaaS, and checks that it works. Use when the user asks to deploy, release, update or roll back the application.
---

# Deploy the application

**Status: written, not yet run on a live account.**

## Before you start

- `python -m pytest -q` and `python scripts/evaluate_agent.py` must pass. Stop if they do not.
- The user keeps every secret in `/opt/microflow/.env` on the server. Tell them which names are needed; never ask for the values.

| Name | Where it comes from |
|---|---|
| `DATABASE_URL` | RDS private address, `postgresql+psycopg://...` |
| `REDIS_URL` | DCS private address |
| `MICROFLOW_MASTER_KEY_CIPHERTEXT` | A 32-byte key, base64, encrypted with the DEW key from the Terraform output |
| `MICROFLOW_ENV=production` | Makes the API refuse to start with missing or weak secrets, and turns off the demo users |
| `MICROFLOW_JWT_SECRET` | Random value of 32 characters or more, different from the master key |
| `OBS_BUCKET`, `OBS_ENDPOINT`, `MICROFLOW_ARCHIVE=obs` | Terraform output |
| `MAAS_API_KEY` | ModelArts Studio console |
| `HUAWEICLOUD_SDK_AK`, `HUAWEICLOUD_SDK_SK` | Needed today for DEW and OBS. To be replaced by a server agency with temporary keys |

## Steps

1. Build the image: `docker build -t microflow:$(git rev-parse --short HEAD) .`
2. Copy it to the server and start the API and the dashboard behind an HTTPS proxy on port 443.
3. Check `GET /api/health`, then `GET /api/platform`. The second one must show Huawei KMS, PostgreSQL, Redis and Huawei OBS under "running_now".
4. Run `python scripts/check_llm.py` on the server. Create the first user with `python scripts/create_user.py`.
5. Keep the previous image. If a check fails, start the previous image again and run the **troubleshoot** skill.
