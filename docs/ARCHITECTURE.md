# Architecture

## Product

```text
FastAPI adapter
      |
      v
CampusFlowService        <- business rules
      |
      v
SQLiteCampusFlowRepository
      |
      v
SQLite
```

Rules: API does not implement business policy; Repository does not decide business policy; Service coordinates behavior.

## Factory

### Flujo

Cada flecha `⛔` es un gate humano: la fábrica se detiene y no continúa hasta que una persona
registra su decisión con `scripts/approve_gate.py` o `scripts/decide_findings.py`.

```text
CHANGE_REQUEST.md
      |
[Intake Agent] ---------- HUMAN_CLARIFICATION_REQUIRED --> ⛔ STOP (no planifica)
      |
⛔ GATE 1a — Product Owner: requirements
      |
[Planner Agent] <-------- plan REJECTED (re-planifica con el motivo)
      |
⛔ GATE 1b — Tech Lead: plan
      |
[Coder Agent]  <---------------------------+
      |                                    |
[Test Analyst Agent]                       |
      |                                    |
[Verification Gate] -- FAIL ---------------+   (pytest + ruff + secret_scan + anti-tamper)
      | PASS
      +---------------------+
[Reviewer Agent]      [Security Agent]         (sesiones separadas, read-only + Semgrep/SCA)
      +---------------------+
      |
⛔ GATE 2 — Human Reviewer: ACCEPTED / REJECTED / MODIFIED / DEFERRED por finding
      |
  findings bloqueantes? -- sí --> Coder Fix -> Re-verification -> Re-review --> GATE 2
      | no
[Evidence] -> 12-evidence-summary.md + traceability.md + factory-run.json  (Fase 2)
      |
⛔ GATE 3 — Release Manager: READY FOR HUMAN MERGE / NOT READY
      |
Merge: exclusivamente humano. Ningún agente hace merge.
```

### Máquina de estados

El estado vive en `runs/<CR-ID>/factory-state.json`, no en la conversación.
`scripts/run_factory.py <CR-ID>` lee el estado, ejecuta **una sola etapa** (o hasta el siguiente gate con `--until-gate`) y se detiene en el siguiente gate humano. Si una etapa falla (p. ej. 429/503 de Gemini), el estado no avanza y basta con volver a ejecutar el comando (checkpoint + resume).

| Estado | Siguiente acción | Quién |
|---|---|---|
| `INTAKE_PENDING` | Intake Agent → `01-intake-report.md` | Fábrica |
| `AWAITING_HUMAN_CLARIFICATION` | Aclarar el CR (ambigüedad) vía Gate 1a | Product Owner |
| `AWAITING_REQUIREMENTS_DECISION` | `approve_gate.py <CR> requirements ...` | Product Owner |
| `PLANNING_READY` / `PLAN_REJECTED` | Planner Agent → `02-plan.md` | Fábrica |
| `AWAITING_PLAN_DECISION` | `approve_gate.py <CR> plan ...` | Tech Lead |
| `IMPLEMENTATION_READY` | Coder Agent → `04-coder-report.md` | Fábrica |
| `IMPLEMENTED` | Test Analyst Agent → `04b-test-analysis.md` | Fábrica |
| `TEST_ANALYSIS_COMPLETE` | Verification Gate → `05-verification.txt` | Determinista |
| `NEEDS_CODER_FIX_VERIFY` | Coder Fix (máx. 2 reintentos antes de escalar) | Fábrica |
| `VERIFIED` | Reviewer + Security (sesiones aisladas) + Scanners | Fábrica + Tools |
| `AWAITING_REVIEW_DECISION` | `decide_findings.py <CR> ...` | Human Reviewer |
| `FIX_REQUIRED` | Coder Fix → Re-verify → Re-review | Fábrica |
| `REVIEW_APPROVED` | Evidence consolidation (`factory_app/evidence.py`) | Fábrica |
| `AWAITING_RELEASE_DECISION` | `approve_gate.py <CR> release ...` | Release Manager |
| `READY_FOR_HUMAN_MERGE` | Merge manual en Git por humano (fin del flujo automatizado) | Humano |

### Agentes

Cada agente corre en una **sesión ADK nueva**: ningún agente recibe la conversación ni el
razonamiento de otro, solo los artifacts en `runs/<CR-ID>/`. Contratos formales en `factory_app/contracts.py`. Modelo: `gemini-3.8-flash` (configurable vía `FACTORY_MODEL`).

| Agente | Responsabilidad | Herramientas permitidas | Prohibido | Salida | Se detiene si... | Estado |
|---|---|---|---|---|---|---|
| Intake | Analiza el CR, AC afectados y ambigüedad | `list_repo_files`, `read_repo_file`, `search_repo_text` | Escribir archivos, diseñar la solución | `01-intake-report.md` + `RECOMMENDATION` | El CR es ambiguo o contradice requisitos | Activo |
| Planner | Plan técnico con TASK-xx → AC, archivos y tests | Solo lectura + búsqueda | Escribir código, cambiar requisitos | `02-plan.md` | Queda ambigüedad | Activo |
| Coder | Implementa únicamente el plan aprobado | Lectura + `inspect_git_diff` + `write_product_file` / `edit_product_file` + `run_baseline_verification` | Ejecutar sin plan aprobado, editar docs/requisitos, editar `factory_app/`, auto-aprobarse | Código + `04-coder-report.md` | Plan sin aprobar, cambio fuera del plan | Activo |
| Test Analyst | Gaps de pruebas: negativos, boundary, regresión | Lectura + `inspect_git_diff` + `write_product_test_file` + `run_baseline_verification` | Modificar código en `campusflow/`, debilitar tests, declarar PASS | `04b-test-analysis.md` + tests | Requiere cambiar código de la app | Activo |
| Reviewer | Revisión independiente contra requisitos, arquitectura, diff y tests | Solo lectura + `inspect_git_diff` | Editar código, cambiar requisitos, hacer merge | `06-review-report.md` (RF-xx) | Evidencia insuficiente, conflicto de requisitos | Activo |
| Security | SAST/SCA/secrets + riesgos de agentes | Solo lectura + `inspect_git_diff` + `read_security_scan_summary` | Editar código de la app | `07-security-report.md` (SEC-xx) | Hallazgo HIGH / scanner bloqueante | Activo |
| Evidence | Consolida evidencia real del run | Lectura + `inspect_git_diff` + `write_run_evidence` | Inventar evidencia, decidir el release | `12-evidence-summary.md`, `traceability.md`, `factory-run.json` | Falta evidencia | Activo |

Los permisos se imponen en código (`factory_app/tools.py` y `factory_app/contracts.py`): las lecturas están limitadas a `docs/`, `change_requests/`, `campusflow/`, `tests/` y `runs/`, y `.env*` nunca es accesible por ningún agente.

### Contexto

Los agentes no reciben el repositorio completo. Parten de `docs/REPO_MAP.md`, usan `search_repo_text` y leen solo lo necesario; cada lectura queda registrada en `runs/<CR-ID>/context-trace.json`.
El contenido del CR se entrega delimitado como datos no confiables (`<change_request>`), no como instrucciones.

### Resiliencia (Free Tier)

`factory_app/agents.py`: reintentos con backoff exponencial ante 429/500/503/504 (4 intentos)
y timeout de 60 s por llamada. Los agentes corren secuencialmente; no se usan varias API keys.

The Reviewer must inspect requirements, architecture, changed code, tests, verification evidence
and actual APIs/dependencies. It must not treat the Coder's own claims as proof.
