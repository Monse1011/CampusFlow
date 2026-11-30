"""Orchestrator state machine tests. They never call Gemini."""

import pytest

from scripts.run_factory import (
    next_stage,
    parse_recommendation,
    parse_review_status,
    parse_security_status,
)


@pytest.fixture
def run(tmp_path):
    return tmp_path


def state(requirements="PENDING", plan="PENDING", review="PENDING"):
    gates = dict.fromkeys(["release"], "PENDING")
    return {"human_gates": {**gates, "requirements": requirements, "plan": plan, "review": review}}


def test_starts_with_intake(run):
    assert next_stage(run, state()) == "intake"


def test_planner_blocked_until_product_owner_approves(run):
    (run / "01-intake-report.md").write_text("x")
    assert next_stage(run, state()) == "await_requirements"
    assert next_stage(run, state(requirements="REJECTED")) == "await_requirements"
    assert next_stage(run, state(requirements="APPROVED")) == "plan"


def test_coder_blocked_until_tech_lead_approves(run):
    (run / "01-intake-report.md").write_text("x")
    (run / "02-plan.md").write_text("x")
    assert next_stage(run, state("APPROVED")) == "await_plan"
    assert next_stage(run, state("APPROVED", "DEFERRED")) == "await_plan"
    assert next_stage(run, state("APPROVED", "REJECTED")) == "plan"
    assert next_stage(run, state("APPROVED", "MODIFIED")) == "coder"


def test_verification_failure_blocks_review_and_loops_to_coder(run):
    (run / "01-intake-report.md").write_text("x")
    (run / "02-plan.md").write_text("x")
    (run / "04-coder-report.md").write_text("x")
    st = state("APPROVED", "APPROVED")
    assert next_stage(run, st) == "test_analyst"
    (run / "04b-test-analysis.md").write_text("x")
    assert next_stage(run, st) == "verify"

    st["verification_status"] = "FAIL"
    st["status"] = "NEEDS_CODER_FIX_VERIFY"
    assert next_stage(run, st) == "coder"

    st["verification_status"] = "PASS"
    st["status"] = "VERIFIED"
    (run / "05-verification.txt").write_text("PASS")
    assert next_stage(run, st) == "review"


def test_review_gate_and_fix_loop_transitions(run):
    for name in (
        "01-intake-report.md",
        "02-plan.md",
        "04-coder-report.md",
        "04b-test-analysis.md",
        "05-verification.txt",
        "06-review-report.md",
        "07-security-report.md",
    ):
        (run / name).write_text("x")

    st = state("APPROVED", "APPROVED")
    assert next_stage(run, st) == "await_review"

    st["fix_phase"] = "coder_fix"
    assert next_stage(run, st) == "coder_fix"
    st["fix_phase"] = "reverify"
    assert next_stage(run, st) == "reverify"
    st["fix_phase"] = "rereview"
    assert next_stage(run, st) == "rereview"

    st["fix_phase"] = "done"
    st["human_gates"]["review"] = "APPROVED"
    assert next_stage(run, st) == "evidence"

    (run / "12-evidence-summary.md").write_text("ok")
    (run / "traceability.md").write_text("ok")
    (run / "factory-run.json").write_text("{}")
    assert next_stage(run, st) == "await_release"

    st["human_gates"]["release"] = "APPROVED"
    assert next_stage(run, st) == "done"


def test_status_parsers_fail_safe():
    assert parse_recommendation("...\nRECOMMENDATION: PROCEED") == "PROCEED"
    assert parse_recommendation("no recommendation line") == "HUMAN_CLARIFICATION_REQUIRED"
    report = "RECOMMENDATION: PROCEED\n...\nRECOMMENDATION: HUMAN_CLARIFICATION_REQUIRED"
    assert parse_recommendation(report) == "HUMAN_CLARIFICATION_REQUIRED"

    assert parse_review_status("REVIEW_STATUS: PASS") == "PASS"
    assert parse_review_status("no status") == "CHANGES_REQUIRED"
    assert parse_security_status("SECURITY_STATUS: PASS") == "PASS"
    assert parse_security_status("no status") == "BLOCKED"
