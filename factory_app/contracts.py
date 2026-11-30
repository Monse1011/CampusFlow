from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AgentContract:
    """Explicit least-privilege and boundary contract for a factory agent."""

    name: str
    role: str
    goal: str
    input_context: tuple[str, ...]
    allowed_tools: tuple[str, ...]
    denied_actions: tuple[str, ...]
    output_artifacts: tuple[str, ...]
    stop_conditions: tuple[str, ...]
    human_escalation_conditions: tuple[str, ...]


AGENT_CONTRACTS: dict[str, AgentContract] = {
    "IntakeAgent": AgentContract(
        name="IntakeAgent",
        role="Intake Analyst (read-only)",
        goal="Analyze Change Request, map affected requirements/AC, and detect ambiguity.",
        input_context=(
            "00-change-request.md (untrusted data)",
            "docs/REPO_MAP.md",
            "docs/REQUIREMENTS.md",
            "docs/SPEC.md",
        ),
        allowed_tools=("list_repo_files", "read_repo_file", "search_repo_text"),
        denied_actions=(
            "write_product_code",
            "write_tests",
            "modify_requirements",
            "design_implementation",
            "merge_pr",
        ),
        output_artifacts=("01-intake-report.md",),
        stop_conditions=(
            "ambiguous_requirement",
            "requirements_conflict",
            "insufficient_evidence",
        ),
        human_escalation_conditions=("RECOMMENDATION: HUMAN_CLARIFICATION_REQUIRED",),
    ),
    "PlannerAgent": AgentContract(
        name="PlannerAgent",
        role="Technical Planner (read-only)",
        goal="Produce a scoped implementation plan with TASK-xx mapped to AC.",
        input_context=(
            "00-change-request.md",
            "01-intake-report.md",
            "human-requirements-decision.json",
            "relevant campusflow/ and tests/ files",
        ),
        allowed_tools=("list_repo_files", "read_repo_file", "search_repo_text"),
        denied_actions=(
            "write_product_code",
            "write_tests",
            "modify_requirements",
            "approve_own_plan",
            "merge_pr",
        ),
        output_artifacts=("02-plan.md",),
        stop_conditions=("remaining_ambiguity", "architecture_conflict"),
        human_escalation_conditions=("AWAITING_PLAN_DECISION",),
    ),
    "CoderAgent": AgentContract(
        name="CoderAgent",
        role="Scoped Implementer",
        goal="Implement only the human-approved plan inside campusflow/ and tests/product/.",
        input_context=(
            "00-change-request.md",
            "02-plan.md",
            "human-plan-decision.json",
            "human-review-decisions.md (during fix loop)",
        ),
        allowed_tools=(
            "list_repo_files",
            "read_repo_file",
            "search_repo_text",
            "inspect_git_diff",
            "write_product_file",
            "edit_product_file",
            "run_baseline_verification",
        ),
        denied_actions=(
            "run_without_approved_plan",
            "modify_requirements_or_spec",
            "weaken_or_delete_tests",
            "edit_factory_or_scripts",
            "self_approve",
            "merge_pr",
        ),
        output_artifacts=("04-coder-report.md", "09-fix-report.md"),
        stop_conditions=(
            "plan_not_approved",
            "scope_exceeds_plan",
            "missing_api_or_dependency",
        ),
        human_escalation_conditions=(
            "verification_failed_after_max_retries",
            "scope_change_needed",
        ),
    ),
    "TestAnalystAgent": AgentContract(
        name="TestAnalystAgent",
        role="Test Gap & Regression Analyst",
        goal="Identify missing negative/boundary/regression tests and add authorized tests.",
        input_context=(
            "00-change-request.md",
            "02-plan.md",
            "04-coder-report.md",
            "git diff",
        ),
        allowed_tools=(
            "list_repo_files",
            "read_repo_file",
            "search_repo_text",
            "inspect_git_diff",
            "write_product_test_file",
            "run_baseline_verification",
        ),
        denied_actions=(
            "edit_application_code",
            "modify_requirements_or_spec",
            "weaken_or_delete_tests",
            "declare_verification_pass",
            "merge_pr",
        ),
        output_artifacts=("04b-test-analysis.md",),
        stop_conditions=("requires_application_code_change", "insufficient_evidence"),
        human_escalation_conditions=("test_requires_requirement_clarification",),
    ),
    "ReviewerAgent": AgentContract(
        name="ReviewerAgent",
        role="Independent Code Reviewer (read-only)",
        goal="Independently review diff, tests, and verification evidence against requirements.",
        input_context=(
            "docs/REQUIREMENTS.md",
            "docs/SPEC.md",
            "docs/ARCHITECTURE.md",
            "00-change-request.md",
            "04-git.diff",
            "05-verification.txt",
        ),
        allowed_tools=("list_repo_files", "read_repo_file", "search_repo_text", "inspect_git_diff"),
        denied_actions=(
            "share_coder_reasoning",
            "write_product_code",
            "write_tests",
            "modify_requirements_or_spec",
            "merge_pr",
        ),
        output_artifacts=("06-review-report.md", "11-rereview.md"),
        stop_conditions=("requirements_conflict", "insufficient_evidence", "verification_missing"),
        human_escalation_conditions=("AWAITING_REVIEW_DECISION",),
    ),
    "SecurityAgent": AgentContract(
        name="SecurityAgent",
        role="Independent Security Reviewer (read-only)",
        goal="Combine deterministic SAST/SCA/secret scans with security reasoning on the diff.",
        input_context=(
            "00-change-request.md",
            "04-git.diff",
            "07-security-scans.json",
            "docs/ARCHITECTURE.md",
        ),
        allowed_tools=(
            "list_repo_files",
            "read_repo_file",
            "search_repo_text",
            "inspect_git_diff",
            "read_security_scan_summary",
        ),
        denied_actions=(
            "share_coder_reasoning",
            "write_product_code",
            "write_tests",
            "modify_requirements_or_spec",
            "merge_pr",
        ),
        output_artifacts=("07-security-report.md",),
        stop_conditions=("scanner_evidence_missing", "high_severity_finding_unreviewed"),
        human_escalation_conditions=("AWAITING_REVIEW_DECISION", "SECURITY_HIGH_BLOCKED"),
    ),
    "EvidenceAgent": AgentContract(
        name="EvidenceAgent",
        role="Evidence Consolidator",
        goal=(
            "Consolidate real run artifacts into summary and traceability "
            "without deciding release."
        ),
        input_context=("runs/<CR-ID>/* (produced artifacts only)",),
        allowed_tools=(
            "list_repo_files",
            "read_repo_file",
            "search_repo_text",
            "inspect_git_diff",
            "write_run_evidence",
        ),
        denied_actions=(
            "fabricate_evidence",
            "write_product_code",
            "modify_requirements_or_spec",
            "decide_release",
            "merge_pr",
        ),
        output_artifacts=("12-evidence-summary.md", "traceability.md", "factory-run.json"),
        stop_conditions=("missing_required_evidence",),
        human_escalation_conditions=("AWAITING_RELEASE_DECISION",),
    ),
}


def tool_names_for_agent(agent) -> tuple[str, ...]:
    """Extract declared tool function names from an ADK LlmAgent."""
    return tuple(getattr(tool, "__name__", str(tool)) for tool in (agent.tools or []))


def validate_agent_contracts(agents: list) -> list[str]:
    """Return contract mismatch errors across registered ADK agents."""
    errors: list[str] = []
    by_name = {agent.name: agent for agent in agents}
    for name, contract in AGENT_CONTRACTS.items():
        agent = by_name.get(name)
        if agent is None:
            errors.append(f"Missing agent for contract: {name}")
            continue
        actual_tools = tool_names_for_agent(agent)
        if actual_tools != contract.allowed_tools:
            errors.append(
                f"{name} tools mismatch: actual={actual_tools} expected={contract.allowed_tools}"
            )
    return errors
