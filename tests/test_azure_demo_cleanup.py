"""Verify the Azure demo cleanup guards without calling Azure."""

import json
import os
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "infra" / "azure" / "demo.sh"


def run_cleanup(tmp_path: Path, tags: dict) -> tuple[subprocess.CompletedProcess, list]:
    cli = tmp_path / "fake-az"
    log = tmp_path / "calls.jsonl"
    cli.write_text(
        """#!/usr/bin/env python3
import json
import os
import sys
from pathlib import Path

args = sys.argv[1:]
log = Path(os.environ["MOCK_AZ_CALLS"])
prior = log.read_text().splitlines() if log.exists() else []
with log.open("a") as out:
    print(json.dumps(args), file=out)
if args[:2] == ["group", "exists"]:
    deleted = any(json.loads(call)[:2] == ["group", "delete"] for call in prior)
    print("false" if deleted else "true")
elif args[:2] == ["group", "show"]:
    print(os.environ["MOCK_AZ_TAGS"])
elif args[:2] not in [["group", "delete"], ["group", "wait"]]:
    raise SystemExit(2)
"""
    )
    cli.chmod(0o700)
    env = {
        **os.environ,
        "OLIST_AZ_BIN": str(cli),
        "OLIST_LOCATION": "eastus",
        "OLIST_SUBSCRIPTION_ID": "00000000-0000-0000-0000-000000000001",
        "OLIST_RUN_ID": "fixture",
        "OLIST_OUTPUT_DIR": str(tmp_path / "outputs"),
        "MOCK_AZ_CALLS": str(log),
        "MOCK_AZ_TAGS": json.dumps(tags),
    }
    result = subprocess.run(
        ["bash", str(SCRIPT), "cleanup"], env=env, text=True, capture_output=True
    )
    calls = [json.loads(line) for line in log.read_text().splitlines()]
    return result, calls


def test_cleanup_rejects_an_unrelated_group(tmp_path):
    result, calls = run_cleanup(tmp_path, {"project": "unrelated", "run": "fixture"})
    assert result.returncode == 1
    assert [call[:2] for call in calls] == [["group", "exists"], ["group", "show"]]


def test_cleanup_verifies_deletion_for_its_tagged_group(tmp_path):
    result, calls = run_cleanup(
        tmp_path, {"project": "olist-portfolio-demo", "run": "fixture"}
    )
    assert result.returncode == 0, result.stderr
    assert [call[:2] for call in calls] == [
        ["group", "exists"],
        ["group", "show"],
        ["group", "delete"],
        ["group", "wait"],
        ["group", "exists"],
    ]
    assert all("rg-olist-demo-fixture" in call for call in calls)
    assertion = tmp_path / "outputs" / "fixture" / "evidence" / "cleanup.json"
    assert json.loads(assertion.read_text())["resource_group_exists"] is False
