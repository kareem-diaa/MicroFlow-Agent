"""Huawei Cloud map: which service takes over each local part, and how far the work is.

Stages: "ready"    the code path exists and is tested locally (with a stand-in where a cloud account is needed)
        "written"  configuration or infrastructure code exists but has not been run on Huawei Cloud
        "planned"  next phase
"""
from __future__ import annotations

import os

from ..agent import llm
from ..config import DATABASE_URL, REDIS_URL

SERVICES = [
    # part, Huawei service, stage, reference file
    ("AI agent model", "ModelArts Studio (MaaS)", "ready", "backend/agent/llm.py"),
    ("Agent and API server", "Elastic Cloud Server (ECS)", "written", "infra/huawei/terraform/main.tf"),
    ("Database", "RDS for PostgreSQL", "written", "infra/huawei/terraform/main.tf"),
    ("Cache", "Distributed Cache Service (DCS) for Redis", "written", "infra/huawei/terraform/main.tf"),
    ("Master key", "Data Encryption Workshop (DEW/KMS)", "ready", "backend/cloud/keys.py"),
    ("Encrypted originals", "Object Storage Service (OBS)", "ready", "backend/cloud/storage.py"),
    ("Network isolation", "Virtual Private Cloud (VPC)", "written", "infra/huawei/terraform/main.tf"),
    ("Logs and alarms", "LTS and Cloud Eye", "planned", "docs/HUAWEI_CLOUD.md"),
    ("Build and operate", "CodeArts Agent skills", "written", ".codeartsdoer/skills"),
]


def _now(part: str) -> str:
    if part == "AI agent model":
        return llm.status()["label"]
    if part == "Database":
        return "PostgreSQL" if DATABASE_URL.startswith("postgresql") else "SQLite (local)"
    if part == "Cache":
        return "Redis (encrypted values)" if REDIS_URL else "In memory (local)"
    if part == "Master key":
        return "Huawei KMS" if os.getenv("MICROFLOW_MASTER_KEY_CIPHERTEXT") else "Environment variable" if os.getenv("MICROFLOW_MASTER_KEY") else "Development key file"
    if part == "Encrypted originals":
        return {"obs": "Huawei OBS", "local": "Encrypted local folder"}.get(os.getenv("MICROFLOW_ARCHIVE", "off"), "Off")
    return "Local machine" if part == "Agent and API server" else "-"


def platform_status() -> list[dict]:
    return [{"part": part, "huawei_service": service, "stage": stage, "running_now": _now(part), "code": code}
            for part, service, stage, code in SERVICES]
