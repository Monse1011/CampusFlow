import os

from google.adk.agents.llm_agent import LlmAgent
from google.adk.models.google_llm import Gemini
from google.genai import types

from .prompts import (
    CODER_INSTRUCTION,
    EVIDENCE_INSTRUCTION,
    INTAKE_INSTRUCTION,
    PLANNER_INSTRUCTION,
    REVIEWER_INSTRUCTION,
    SECURITY_INSTRUCTION,
    TEST_ANALYST_INSTRUCTION,
)
from .tools import (
    edit_product_file,
    inspect_git_diff,
    list_repo_files,
    read_repo_file,
    read_security_scan_summary,
    run_baseline_verification,
    search_repo_text,
    write_product_file,
    write_product_test_file,
    write_run_evidence,
)

# Normalize GEMINI_API_KEY (SPEC) and GOOGLE_API_KEY (ADK) so either works locally.
if os.environ.get("GEMINI_API_KEY") and not os.environ.get("GOOGLE_API_KEY"):
    os.environ["GOOGLE_API_KEY"] = os.environ["GEMINI_API_KEY"]

# Free Tier returns 429/503 under load: exponential backoff instead of failing the run,
# and a per-request timeout so an overloaded model fails visibly (worst case ~5 min).
# FACTORY_MODEL / FACTORY_LITE_MODEL switch models without code changes under quota/load.
_RETRY = types.HttpRetryOptions(
    attempts=2, initial_delay=3, max_delay=15, http_status_codes=[429, 500, 503, 504]
)
_CLIENT_KWARGS = {"http_options": types.HttpOptions(timeout=60_000)}
_STANDARD_NAME = os.environ.get("FACTORY_MODEL", "gemini-3.8-flash")
_LITE_NAME = os.environ.get("FACTORY_LITE_MODEL") or _STANDARD_NAME
DEFAULT_FALLBACK_MODELS = (
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite-preview",
    "gemini-flash-lite-latest",
)

GEMINI_MODEL = Gemini(model=_STANDARD_NAME, retry_options=_RETRY, client_kwargs=_CLIENT_KWARGS)
LITE_GEMINI_MODEL = Gemini(model=_LITE_NAME, retry_options=_RETRY, client_kwargs=_CLIENT_KWARGS)


def build_gemini_model(model_name: str) -> Gemini:
    """Construct a Gemini model adapter with consistent retry and timeout policy."""
    return Gemini(model=model_name, retry_options=_RETRY, client_kwargs=_CLIENT_KWARGS)


READ_TOOLS = [list_repo_files, read_repo_file, search_repo_text]

intake_agent = LlmAgent(
    name="IntakeAgent",
    model=GEMINI_MODEL,
    description="Analyzes a Change Request and determines whether it is ready for planning.",
    instruction=INTAKE_INSTRUCTION,
    tools=READ_TOOLS,
    output_key="intake_report",
)

planner_agent = LlmAgent(
    name="PlannerAgent",
    model=GEMINI_MODEL,
    description="Creates an implementation plan without changing code.",
    instruction=PLANNER_INSTRUCTION + "\n\nIntake report:\n{intake_report}",
    tools=READ_TOOLS,
    output_key="implementation_plan",
)

coder_agent = LlmAgent(
    name="CoderAgent",
    model=GEMINI_MODEL,
    description="Implements only a human-approved plan inside campusflow/ and tests/product/.",
    instruction=CODER_INSTRUCTION,
    tools=[
        *READ_TOOLS,
        inspect_git_diff,
        write_product_file,
        edit_product_file,
        run_baseline_verification,
    ],
    output_key="coder_report",
)

test_analyst_agent = LlmAgent(
    name="TestAnalystAgent",
    model=LITE_GEMINI_MODEL,
    description="Finds test gaps and adds authorized product tests without editing app code.",
    instruction=TEST_ANALYST_INSTRUCTION,
    tools=[
        *READ_TOOLS,
        inspect_git_diff,
        write_product_test_file,
        run_baseline_verification,
    ],
    output_key="test_analysis",
)

reviewer_agent = LlmAgent(
    name="ReviewerAgent",
    model=GEMINI_MODEL,
    description="Independent read-only software reviewer.",
    instruction=REVIEWER_INSTRUCTION,
    tools=[*READ_TOOLS, inspect_git_diff],
    output_key="review_report",
)

security_agent = LlmAgent(
    name="SecurityAgent",
    model=GEMINI_MODEL,
    description="Independent read-only security reviewer.",
    instruction=SECURITY_INSTRUCTION,
    tools=[*READ_TOOLS, inspect_git_diff, read_security_scan_summary],
    output_key="security_report",
)

evidence_agent = LlmAgent(
    name="EvidenceAgent",
    model=LITE_GEMINI_MODEL,
    description="Consolidates evidence without making the final release decision.",
    instruction=EVIDENCE_INSTRUCTION,
    tools=[*READ_TOOLS, inspect_git_diff, write_run_evidence],
    output_key="evidence_summary",
)

ALL_AGENTS = [
    intake_agent,
    planner_agent,
    coder_agent,
    test_analyst_agent,
    reviewer_agent,
    security_agent,
    evidence_agent,
]
