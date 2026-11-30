"""Tests for Gate 2 finding decisions, fix loop, and secret scanner."""

import json
import subprocess

import pytest

from scripts.decide_findings import extract_findings, record_finding_decisions
from scripts.secret_scan import scan_repo_secrets


@pytest.fixture
def review_run(tmp_path):
    run = tmp_path / "CR-002"
    run.mkdir()
    for name in ("01-intake-report.md", "02-plan.md", "04-coder-report.md", "05-verification.txt"):
        (run / name).write_text("ok", encoding="utf-8")
    (run / "06-review-report.md").write_text(
        "- RF-01 [MUST FIX]: Enforce ownership in Service.\n"
        "- RF-02 [OPTIONAL]: Rename local variable.\n"
        "REVIEW_STATUS: CHANGES_REQUIRED\n",
        encoding="utf-8",
    )
    (run / "07-security-report.md").write_text(
        "- SEC-01 [HIGH]: Client-supplied owner_id trusted.\n"
        "SECURITY_STATUS: BLOCKED\n",
        encoding="utf-8",
    )
    state = {
        "change_id": "CR-002",
        "status": "AWAITING_REVIEW_DECISION",
        "human_gates": {
            "requirements": "APPROVED",
            "plan": "APPROVED",
            "review": "PENDING",
            "release": "PENDING",
        },
        "decision_log": [],
    }
    (run / "factory-state.json").write_text(json.dumps(state), encoding="utf-8")
    return run


def test_extract_findings_parses_review_and_security(review_run):
    findings = extract_findings(review_run)
    by_id = {f["id"]: f for f in findings}
    assert by_id["RF-01"]["severity"] == "MUST FIX"
    assert by_id["RF-02"]["severity"] == "OPTIONAL"
    assert by_id["SEC-01"]["severity"] == "HIGH"


def test_blocking_findings_require_explicit_decision(review_run):
    with pytest.raises(SystemExit, match="SEC-01"):
        record_finding_decisions(
            review_run,
            "Ashley",
            {"RF-01": ("ACCEPTED", "Fix ownership")},
        )


def test_accepted_findings_trigger_fix_loop(review_run):
    out = record_finding_decisions(
        review_run,
        "Ashley",
        {
            "RF-01": ("ACCEPTED", "Move check to Service"),
            "SEC-01": ("MODIFIED", "Lookup event owner in repo"),
            "RF-02": ("DEFERRED", "Not needed for CR-002"),
        },
    )
    assert out.is_file()
    state = json.loads((review_run / "factory-state.json").read_text())
    assert state["blocking_fixes_pending"] == ["RF-01", "SEC-01"]
    assert state["fix_phase"] == "coder_fix"
    assert state["human_gates"]["review"] == "MODIFIED"


def test_secret_scanner_detects_leaked_key_in_tracked_repo(tmp_path):
    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)
    fake_key = "AIza" + "B" * 35
    (tmp_path / "leak.py").write_text(f'KEY = "{fake_key}"\n', encoding="utf-8")
    subprocess.run(["git", "add", "leak.py"], cwd=tmp_path, check=True, capture_output=True)
    result = scan_repo_secrets(tmp_path)
    assert not result["ok"]
    assert result["findings"][0]["rule"] == "google_api_key"
