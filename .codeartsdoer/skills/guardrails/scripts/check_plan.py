"""Reads `terraform show -json plan.bin` and refuses unsafe Huawei Cloud plans. Standard library only."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ANYWHERE = {"0.0.0.0/0", "::/0", "", None}
PUBLIC_PORTS = {80, 443}
MAX_DISK_GB = 100
EXPENSIVE = ("huaweicloud_cce_", "huaweicloud_modelarts_", "huaweicloud_dws_", "huaweicloud_gaussdb_")


def check(plan: dict) -> list[str]:
    problems = []
    for change in plan.get("resource_changes", []):
        actions, name, kind = change["change"]["actions"], change["address"], change["type"]
        after = change["change"].get("after") or {}
        if "delete" in actions and kind in ("huaweicloud_rds_instance", "huaweicloud_obs_bucket", "huaweicloud_kms_key"):
            problems.append(f"{name}: this plan deletes stored data or a key")
        if "create" not in actions and "update" not in actions:
            continue
        if kind == "huaweicloud_networking_secgroup_rule" and after.get("direction") == "ingress" and not after.get("remote_group_id"):
            low, high = after.get("port_range_min") or 1, after.get("port_range_max") or 65535
            unknown = change["change"].get("after_unknown", {})
            if after.get("remote_ip_prefix") in ANYWHERE and not unknown.get("remote_group_id") and not (low == high and low in PUBLIC_PORTS):
                problems.append(f"{name}: ports {low}-{high} are open to the whole internet")
        if kind == "huaweicloud_obs_bucket":
            if after.get("acl", "private") != "private":
                problems.append(f"{name}: the bucket is not private")
            if not after.get("encryption"):
                problems.append(f"{name}: encryption is off")
        if kind == "huaweicloud_rds_instance" and not after.get("backup_strategy"):
            problems.append(f"{name}: no automatic backup")
        sizes = [after.get("system_disk_size") or 0] + [v.get("size") or 0 for v in after.get("volume") or []]
        if max(sizes) > MAX_DISK_GB:
            problems.append(f"{name}: {max(sizes)} GB disk is above the {MAX_DISK_GB} GB limit for this project")
        if kind.startswith(EXPENSIVE):
            problems.append(f"{name}: {kind} is not part of the agreed stack")
    return problems


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python check_plan.py plan.json")
    found = check(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig")))
    print("\n".join(f"STOP  {p}" for p in found) or "OK    No problems found")
    sys.exit(1 if found else 0)
