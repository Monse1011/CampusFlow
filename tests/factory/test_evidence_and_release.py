"""Tests for evidence consolidation, traceability matrix, factory-run.json, and Gate 3."""

import json

from fastapi.testclient import TestClient

from factory_app.evidence import consolidate_evidence
from scripts import dashboard
from scripts.approve_gate import record_decision


def test_consolidate_evidence_and_release_gate(tmp_path):
    run = tmp_path / "CR-009"
    run.mkdir()
    (run / "00-change-request.md").write_text(
        "# CR-009\n- AC-CR009.1: valid\n- AC-CR009.2: safe\n",
        encoding="utf-8",
    )
    (run / "01-intake-report.md").write_text("RECOMMENDATION: PROCEED", encoding="utf-8")
    (run / "02-plan.md").write_text(
        "| TASK-01 | Service | AC-CR009.1 |\n| TASK-02 | Tests | AC-CR009.2 |\n",
        encoding="utf-8",
    )
    (run / "04-coder-report.md").write_text("ok", encoding="utf-8")
    (run / "04b-test-analysis.md").write_text("ok", encoding="utf-8")
    (run / "04-git.diff").write_text(
        "+++ b/campusflow/service.py\n+++ b/tests/product/test_service.py\n",
        encoding="utf-8",
    )
    (run / "05-verification.txt").write_text("VERIFICATION_GATE: PASS", encoding="utf-8")
    (run / "06-review-report.md").write_text("REVIEW_STATUS: PASS", encoding="utf-8")
    (run / "07-security-report.md").write_text("SECURITY_STATUS: PASS", encoding="utf-8")
    (run / "context-trace.json").write_text(
        json.dumps([{"agent": "IntakeAgent", "model": "gemini-3.5-flash-lite", "tool_calls": [1]}]),
        encoding="utf-8",
    )

    state = {
        "change_id": "CR-009",
        "status": "REVIEW_APPROVED",
        "human_gates": {
            "requirements": "APPROVED",
            "plan": "APPROVED",
            "review": "APPROVED",
            "release": "PENDING",
        },
        "verification": {"status": "PASS", "passed": 10, "failed": 0, "xfailed": 0, "lint": "PASS"},
        "review": {"status": "PASS"},
        "security": {"status": "PASS", "high": 0, "medium": 0},
        "iterations": 1,
        "decision_log": [],
    }
    (run / "factory-state.json").write_text(json.dumps(state), encoding="utf-8")

    run_data = consolidate_evidence(run, state, agent_summary="All artifacts verified.")
    assert run_data["status"] == "AWAITING_RELEASE_DECISION"
    assert (run / "traceability.md").is_file()
    assert (run / "12-evidence-summary.md").is_file()
    assert (run / "factory-run.json").is_file()

    trace_md = (run / "traceability.md").read_text(encoding="utf-8")
    assert "AC-CR009.1" in trace_md
    assert "TASK-01" in trace_md
    assert "campusflow/service.py" in trace_md

    record_decision(run, "release", "APPROVED", "Monserrat", "All evidence checked")
    updated_state = json.loads((run / "factory-state.json").read_text())
    updated_run = json.loads((run / "factory-run.json").read_text())
    assert updated_state["status"] == "READY_FOR_HUMAN_MERGE"
    assert updated_run["status"] == "READY_FOR_HUMAN_MERGE"
    assert updated_run["human_gates"]["release_manager"] == "APPROVED"


def test_dashboard_creates_surprise_cr_run(tmp_path, monkeypatch):
    monkeypatch.setattr(dashboard, "RUNS", tmp_path)
    client = TestClient(dashboard.app)
    resp = client.post(
        "/new-run",
        data={"cr_id": "CR-006", "cr_body": "# CR-006 — Surprise\nAdd audit log."},
        follow_redirects=False,
    )
    assert resp.status_code == 303
    assert resp.headers["location"] == "/runs/CR-006"
    assert (tmp_path / "CR-006" / "00-change-request.md").is_file()
    state = json.loads((tmp_path / "CR-006" / "factory-state.json").read_text())
    assert state["status"] == "INTAKE_PENDING"
