# CampusFlow + Agentic Software Factory — Starter Repository

Starter repository for the UADY course **Ingeniería de Software asistida por IA**.

This repository deliberately separates two systems:

1. **`campusflow/`** — the software product the factory must evolve.
2. **`factory_app/`** — an initial Google ADK skeleton for the software factory.

The goal is not to build the fanciest application. The goal is to engineer a repeatable **Human + AI Software Factory** that can transform a Change Request into verifiable software evidence.

## Reference stack

- Python 3.11+
- Google ADK
- Gemini Developer API via Google AI Studio
- Google Agents CLI
- Git + GitHub
- pytest + ruff
- Semgrep / dependency audit / secret scan (students add/configure)
- GitHub Actions

No Google Cloud billing is required for the starter.

## Setup

```bash
uvx google-agents-cli setup
uv sync
cp .env.example .env
```

Set the Google AI Studio key in `.env`:

```bash
GOOGLE_API_KEY="..."
```

Baseline:

```bash
uv run pytest -q
uv run ruff check campusflow tests factory_app scripts
```

## Run the ADK starter

```bash
uv run adk run factory_app
```

or:

```bash
uv run adk web --port 8000
```

The root ADK workflow currently executes only **Intake -> Planner**. This is intentional: the factory must stop for a human plan approval before implementation.

Run the starter eval dataset with:

```bash
agents-cli eval run
```

## Start a factory run

```bash
uv run python scripts/start_run.py CR-001
uv run python scripts/approve_gate.py CR-001 plan APPROVED "Plan reviewed by Tech Lead"
uv run python scripts/show_run.py CR-001
```

## Student mission

Extend the starter until the factory supports:

```text
Change Request
    |
Intake Agent
    |
Planner Agent
    |
HUMAN GATE: Product Owner / Tech Lead
    |
Coder Agent
    |
Deterministic Verification
    |
+-------------------+
|                   |
Reviewer Agent   Security Agent
|                   |
+---------+---------+
          |
HUMAN REVIEW
          |
Fix (if required)
          |
Re-verification
          |
Re-review
          |
HUMAN RELEASE GATE
          |
PR Evidence
```

### Mandatory principles

- Coder and Reviewer must not share the same review context.
- Reviewer and Security are read-only during first-pass review.
- Requirements are the source of truth.
- Never weaken tests to obtain PASS.
- LLM output is not verification.
- Deterministic checks belong in deterministic tools.
- Important transitions must produce evidence.
- Human decisions must be explicit and auditable.
- Never send secrets or real personal data to the Gemini Free Tier.

## Initial Change Requests

1. `CR-001-waitlist.md`
2. `CR-002-authorization.md`
3. `CR-003-duplicate-registration.md`
4. `CR-004-csv-export.md`
5. `CR-005-ambiguous-priority.md`

CR-005 is intentionally ambiguous. A good factory must stop for clarification rather than inventing policy.

## Completed Factory Capabilities (`entrega-03-final`)

The factory now supports the complete end-to-end Human + AI workflow up to `READY_FOR_HUMAN_MERGE` (with no automatic merge):

1. **Bounded Agents & Contracts ([factory_app/contracts.py](factory_app/contracts.py)):** 7 explicit contracts (`IntakeAgent`, `PlannerAgent`, `CoderAgent`, `TestAnalystAgent`, `ReviewerAgent`, `SecurityAgent`, `EvidenceAgent`) enforced in `factory_app/tools.py`.
2. **State Machine Orchestrator & Dashboard:** `scripts/run_factory.py <CR-ID> [--until-gate]` and `scripts/dashboard.py` (`http://127.0.0.1:8000`) advance one isolated ADK session per stage, persist checkpoints in `factory-state.json`, log context reads in `context-trace.json`, and fail over automatically across Free Tier Gemini models on `429`/`503`.
3. **Deterministic Quality & Security Gates:** `factory_app/verification_gate.py` (anti-tampering SHA-256 + `pytest` + `ruff` + `secret_scan.py`) blocks `Reviewer` and `Security` on any failure; `factory_app/security_scans.py` runs `Semgrep` (`.semgrep/campusflow-rules.yml`), `pip-audit`, and `secret_scan.py`.
4. **Human Gates 1a / 1b / 2 / 3 & Fix Loop:** `scripts/approve_gate.py` and `scripts/decide_findings.py` enforce gate ordering, required evidence, and `ACCEPTED/REJECTED/MODIFIED/DEFERRED` per-finding decisions triggering `coder_fix -> reverify -> rereview`.
5. **Evidence & Traceability:** `factory_app/evidence.py` + `EvidenceAgent` produce `12-evidence-summary.md`, `traceability.md`, and `factory-run.json` for `CR-001`, `CR-002`, `CR-003`, `CR-004` (`READY_FOR_HUMAN_MERGE`) plus `CR-005` (`STOP -> human clarification -> Planner resume`).
6. **Agent Evaluation (`E01`–`E06`):** Run all 6 evaluation scenarios and `agents-cli eval compare` via:
   ```bash
   uv run python scripts/run_factory_evals.py
   ```
   Results and `before/after` comparison are saved under `runs/evals/eval-report.md`.
   *(Note: `agents-cli eval grade` v1.5.0 calls `google.cloud.storage.Client()` even for local metrics, which requires GCP ADC; therefore `scripts/run_factory_evals.py` executes the local `$0` AI Studio guardrail + LLM-judge graders in-process and feeds the results directly to `agents-cli eval compare`.)*

## Live Defense Quickstart (`CR-006` Surprise CR)

```bash
# 1. Verify repo & security scanners
uv run python scripts/verify_repo.py

# 2. Launch local dashboard (includes "Nuevo Run / CR Sorpresa" form)
uv run python scripts/dashboard.py

# Or drive any surprise CR from CLI:
uv run python scripts/run_factory.py CR-006
uv run python scripts/approve_gate.py CR-006 requirements APPROVED "<PO>" "<reason>"
uv run python scripts/run_factory.py CR-006
uv run python scripts/approve_gate.py CR-006 plan APPROVED "<TL>" "<reason>"
uv run python scripts/run_factory.py CR-006 --until-gate
uv run python scripts/decide_findings.py CR-006 "<HR>" "<reason>"
uv run python scripts/run_factory.py CR-006
uv run python scripts/approve_gate.py CR-006 release APPROVED "<RM>" "<reason>"
```
