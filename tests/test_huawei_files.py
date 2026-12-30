"""The Huawei files in the repository: skills, MCP settings, Terraform and the plan checker."""
import importlib.util
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SKILLS = sorted((ROOT / ".codeartsdoer" / "skills").iterdir())

spec = importlib.util.spec_from_file_location("check_plan", ROOT / ".codeartsdoer/skills/guardrails/scripts/check_plan.py")
check_plan = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_plan)


@pytest.mark.parametrize("folder", SKILLS, ids=lambda p: p.name)
def test_skill_follows_the_codearts_format(folder):
    text = (folder / "SKILL.md").read_text(encoding="utf-8")
    head = dict(line.split(": ", 1) for line in text.split("---")[1].strip().splitlines())
    assert head["name"] == folder.name and re.fullmatch(r"[a-z0-9-]{1,64}", head["name"]) and 20 < len(head["description"]) <= 1024


def test_mcp_settings_point_to_the_real_server():
    server = json.loads((ROOT / ".codeartsdoer/mcp/mcp_settings.json").read_text())["mcpServers"]["microflow"]
    assert (ROOT / (server["args"][1].replace(".", "/") + ".py")).exists()


def test_terraform_has_no_secrets_and_no_open_database():
    text = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "infra/huawei/terraform").glob("*.tf"))
    assert not re.search(r'(password|access_key|secret_key)\s*=\s*"', text)
    assert text.count("{") == text.count("}")
    assert 'encryption    = true' in text and 'remote_group_id   = huaweicloud_networking_secgroup.app.id' in text


def _plan(kind, after, actions=("create",)):
    return {"resource_changes": [{"address": f"{kind}.x", "type": kind, "change": {"actions": list(actions), "after": after}}]}


@pytest.mark.parametrize("kind, after, bad", [
    ("huaweicloud_networking_secgroup_rule", {"direction": "ingress", "port_range_min": 5432, "port_range_max": 5432, "remote_ip_prefix": "0.0.0.0/0"}, True),
    ("huaweicloud_networking_secgroup_rule", {"direction": "ingress", "port_range_min": 443, "port_range_max": 443, "remote_ip_prefix": "0.0.0.0/0"}, False),
    ("huaweicloud_networking_secgroup_rule", {"direction": "ingress", "port_range_min": 22, "port_range_max": 22, "remote_ip_prefix": "203.0.113.7/32"}, False),
    ("huaweicloud_obs_bucket", {"acl": "public-read", "encryption": True}, True),
    ("huaweicloud_obs_bucket", {"acl": "private", "encryption": True}, False),
    ("huaweicloud_rds_instance", {"volume": [{"size": 500}], "backup_strategy": [{}]}, True),
    ("huaweicloud_cce_cluster", {}, True),
])
def test_plan_checker(kind, after, bad):
    assert bool(check_plan.check(_plan(kind, after))) is bad


def test_plan_checker_stops_database_deletion():
    assert check_plan.check(_plan("huaweicloud_rds_instance", None, ("delete",)))


def test_a_test_on_huawei_cloud_never_replaces_the_gemini_result():
    spec = importlib.util.spec_from_file_location("live_test", ROOT / "scripts" / "live_test.py")
    live = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(live)
    names = [live.result_file(second, offline, provider).name for second in (False, True) for offline, provider in ((False, "gemini"), (False, "maas"), (True, None))]
    assert names == ["live_test.json", "live_test_maas.json", "live_test_offline.json", "live_test_second.json", "live_test_second_maas.json", "live_test_second_offline.json"]
