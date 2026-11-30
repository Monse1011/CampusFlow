# Repository Map

| Path | Purpose |
|---|---|
| `campusflow/domain.py` | Product entities (`Event`, `Registration`) |
| `campusflow/errors.py` | Domain errors (`InvalidEventError`, `AlreadyRegisteredError`, `AuthorizationError`, etc.) |
| `campusflow/repository.py` | SQLite persistence + waitlist / unique constraints |
| `campusflow/service.py` | Business rules (waitlist, duplicate guard, authorization, CSV export) |
| `campusflow/api.py` | FastAPI HTTP adapter delegating to `CampusFlowService` |
| `factory_app/agent.py` | ADK root agent (`PlanningPipeline`) |
| `factory_app/agents.py` | 7 specialized ADK agents with Flash/Flash-Lite routing + retry |
| `factory_app/contracts.py` | Explicit role, allow/deny, output, and stop-condition contracts |
| `factory_app/tools.py` | Bounded least-privilege read/search/write/diff tools |
| `factory_app/prompts.py` | Role-scoped agent instructions |
| `factory_app/verification_gate.py` | Deterministic pytest/ruff/secret + anti-tampering gate |
| `factory_app/security_scans.py` | Semgrep SAST + pip-audit SCA + secret scan runner |
| `factory_app/evidence.py` | Deterministic consolidation (`12-evidence-summary.md`, `traceability.md`, `factory-run.json`) |
| `.semgrep/campusflow-rules.yml` | Custom SAST rules for CampusFlow and Factory |
| `change_requests/` | Work input (`CR-001`..`CR-005`) |
| `scripts/run_factory.py` | State-machine orchestrator with isolated sessions, fallback, and gates |
| `scripts/approve_gate.py` | Ordered human gate enforcement (`requirements`, `plan`, `review`, `release`) |
| `scripts/decide_findings.py` | Gate 2 per-finding decisions (`ACCEPTED`/`REJECTED`/`MODIFIED`/`DEFERRED`) |
| `scripts/dashboard.py` | Local FastAPI dashboard (`127.0.0.1:8000`) including `/new-run` for live CRs |
| `scripts/secret_scan.py` | Tracked-file secret and `.env*` scanner |
| `scripts/verify_repo.py` | Deterministic repo verifier (`pytest`, `ruff`, `secret_scan`, `semgrep`) |
| `scripts/run_factory_evals.py` | Runs `E01`–`E06` factory evals and `agents-cli eval compare` |
| `tests/` | Product tests, factory tests, and 6-case eval suite |
| `runs/` | Auditable run evidence (`CR-001`..`CR-005`, `evals/`) |
