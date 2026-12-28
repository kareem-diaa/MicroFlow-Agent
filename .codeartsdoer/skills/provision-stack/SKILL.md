---
name: provision-stack
description: Creates the MicroFlow AI environment on Huawei Cloud (VPC, ECS, RDS for PostgreSQL, DCS for Redis, OBS, DEW key) from the Terraform files in this repository. Use when the user asks to provision, create, resize or remove the cloud environment.
---

# Provision the stack

**Status: written, not yet run on a live account.** Fix this file when a step turns out differently.

## Before you start

1. Read `infra/huawei/terraform/` and `docs/HUAWEI_CLOUD.md`.
2. Check that `HW_ACCESS_KEY` and `HW_SECRET_KEY` are set in the user's shell. Never ask for their values, print them or write them to a file.
3. Ask the user for `admin_cidr` and the path of their SSH public key.

## Steps

1. `cd infra/huawei/terraform && terraform init && terraform validate`
2. `terraform plan -out plan.bin && terraform show -json plan.bin > plan.json`
3. Run the **guardrails** skill on `plan.json`. If it reports a problem, fix the Terraform files and start again from step 1.
4. Show the user the list of resources and tell them that running resources use up the competition voucher. Wait for a clear yes.
5. `terraform apply plan.bin`
6. Show the outputs. Continue with the **deploy-app** skill only if the user asks for it.

## Rules

- Never run `apply` or `destroy` without a yes to that exact plan.
- Never open the database or Redis to the internet.
- `terraform destroy` deletes the database. Say so before asking.
