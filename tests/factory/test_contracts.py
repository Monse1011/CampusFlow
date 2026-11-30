from pathlib import Path

from factory_app.agents import ALL_AGENTS
from factory_app.contracts import AGENT_CONTRACTS, validate_agent_contracts

ROOT = Path(__file__).resolve().parents[2]


def test_required_repository_contract_files_exist():
    required = [
        "AGENTS.md",
        "docs/REQUIREMENTS.md",
        "docs/SPEC.md",
        "docs/ARCHITECTURE.md",
        "docs/REPO_MAP.md",
        "factory_app/agent.py",
        "factory_app/agents.py",
        "factory_app/contracts.py",
        "factory_app/tools.py",
    ]
    missing = [path for path in required if not (ROOT / path).is_file()]
    assert not missing, f"Missing contract files: {missing}"


def test_change_requests_exist():
    assert len(list((ROOT / "change_requests").glob("CR-*.md"))) >= 5


def test_env_is_gitignored():
    gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert ".env" in gitignore
    assert ".env.*" in gitignore


def test_all_agent_contracts_match_declared_tools():
    errors = validate_agent_contracts(ALL_AGENTS)
    assert errors == []


def test_read_only_agents_have_no_write_tools():
    write_tools = {"write_product_file", "edit_product_file", "write_product_test_file"}
    for name in ("IntakeAgent", "PlannerAgent", "ReviewerAgent", "SecurityAgent"):
        contract = AGENT_CONTRACTS[name]
        assert not (set(contract.allowed_tools) & write_tools)
