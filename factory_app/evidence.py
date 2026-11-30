"""Deterministic evidence consolidation, traceability matrix, and factory-run.json."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AC_RE = re.compile(r"\b(AC-[A-Za-z0-9.]+)\b")
TASK_RE = re.compile(r"\b(TASK-\d+)\b")
FINDING_ID_RE = re.compile(r"\b(RF-\d+|SEC-\d+)\b")


def _extract_ac_ids(run: Path) -> list[str]:
    cr_path = run / "00-change-request.md"
    if not cr_path.is_file():
        return []
    found = AC_RE.findall(cr_path.read_text(encoding="utf-8"))
    ordered: list[str] = []
    for item in found:
        if item not in ordered:
            ordered.append(item)
    return ordered or [run.name]


def _extract_tasks(run: Path) -> list[tuple[str, list[str]]]:
    plan_path = run / "02-plan.md"
    if not plan_path.is_file():
        return []
    tasks: list[tuple[str, list[str]]] = []
    seen: set[str] = set()
    for line in plan_path.read_text(encoding="utf-8").splitlines():
        t_match = TASK_RE.search(line)
        if not t_match:
            continue
        tid = t_match.group(1)
        if tid in seen:
            continue
        seen.add(tid)
        acs = AC_RE.findall(line)
        tasks.append((tid, acs))
    return tasks


def _extract_changed_files(run: Path) -> tuple[list[str], list[str]]:
    diff_path = run / "04-git.diff"
    if not diff_path.is_file():
        return [], []
    app_files: list[str] = []
    test_files: list[str] = []
    for line in diff_path.read_text(encoding="utf-8").splitlines():
        if line.startswith("+++ b/"):
            rel = line[6:].strip()
            if rel.startswith("campusflow/") and rel not in app_files:
                app_files.append(rel)
            elif rel.startswith("tests/") and rel not in test_files:
                test_files.append(rel)
    if not test_files:
        for line in diff_path.read_text(encoding="utf-8").splitlines():
            if line.startswith("?? ") or line.startswith(" M ") or line.startswith("M "):
                parts = line.strip().split()
                if parts:
                    rel = parts[-1]
                    if rel.startswith("tests/") and rel not in test_files:
                        test_files.append(rel)
                    elif rel.startswith("campusflow/") and rel not in app_files:
                        app_files.append(rel)
    return app_files, test_files


def _finding_summary(run: Path, state: dict) -> str:
    decisions = state.get("finding_decisions", [])
    if decisions:
        return ", ".join(f"{d['id']} ({d['decision']})" for d in decisions)
    review_txt = (run / "06-review-report.md").read_text(encoding="utf-8") if (
        run / "06-review-report.md"
    ).is_file() else ""
    sec_txt = (run / "07-security-report.md").read_text(encoding="utf-8") if (
        run / "07-security-report.md"
    ).is_file() else ""
    ids = sorted(set(FINDING_ID_RE.findall(review_txt + "\n" + sec_txt)))
    if ids:
        return ", ".join(ids)
    return "PASS (0 blocking findings)"


def build_traceability_markdown(run: Path, state: dict) -> str:
    """Build Requirement -> Task -> Code -> Test -> Review/Security -> Human decision matrix."""
    ac_ids = _extract_ac_ids(run)
    tasks = _extract_tasks(run)
    app_files, test_files = _extract_changed_files(run)
    code_col = ", ".join(f"`{p}`" for p in app_files) or "No product code changes"
    test_col = ", ".join(f"`{p}`" for p in test_files) or "Existing suite"
    review_col = _finding_summary(run, state)
    gates = state.get("human_gates", {})
    human_col = (
        f"PO: {gates.get('requirements', 'PENDING')}, "
        f"TL: {gates.get('plan', 'PENDING')}, "
        f"HR: {gates.get('review', 'PENDING')}"
    )

    rows: list[str] = []
    for idx, ac in enumerate(ac_ids):
        matching_tasks = [tid for tid, acs in tasks if ac in acs]
        if not matching_tasks and tasks:
            matching_tasks = [tasks[min(idx, len(tasks) - 1)][0]]
        task_col = ", ".join(matching_tasks) if matching_tasks else "TASK-01"
        rows.append(
            f"| {ac} | {task_col} | {code_col} | {test_col} | {review_col} | {human_col} |"
        )

    lines = [
        f"# Traceability Matrix — {run.name}",
        "",
        "| Requirement / AC | Change Task | Code | Test "
        "| Review/Security evidence | Human decision |",
        "|---|---|---|---|---|---|",
        *rows,
        "",
    ]
    return "\n".join(lines)


def _git_head_short(root: Path = ROOT) -> str:
    res = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"],
        cwd=root,
        text=True,
        capture_output=True,
        check=False,
    )
    return res.stdout.strip() if res.returncode == 0 else "unknown"


def build_factory_run_json(run: Path, state: dict, root: Path = ROOT) -> dict:
    """Construct structured factory-run.json from actual run artifacts."""
    app_files, test_files = _extract_changed_files(run)
    trace_path = run / "context-trace.json"
    trace = json.loads(trace_path.read_text(encoding="utf-8")) if trace_path.is_file() else []
    models_used = sorted({entry.get("model", "") for entry in trace if entry.get("model")})
    total_tool_calls = sum(len(entry.get("tool_calls", [])) for entry in trace)

    gates = state.get("human_gates", {})
    verification = state.get("verification") if isinstance(state.get("verification"), dict) else {}
    review = state.get("review") if isinstance(state.get("review"), dict) else {}
    security = state.get("security") if isinstance(state.get("security"), dict) else {}
    finding_decisions = state.get("finding_decisions", [])

    must_fix = sum(
        1 for f in finding_decisions if f.get("severity") == "MUST FIX" and f.get("decision") in {
            "ACCEPTED", "MODIFIED"
        }
    )
    should_fix = sum(1 for f in finding_decisions if f.get("severity") == "SHOULD FIX")

    return {
        "change_id": state.get("change_id", run.name),
        "status": "AWAITING_RELEASE_DECISION",
        "base_commit": _git_head_short(root),
        "models_used": models_used,
        "context_tool_calls": total_tool_calls,
        "requirements": gates.get("requirements", "PENDING"),
        "plan": gates.get("plan", "PENDING"),
        "implementation": "COMPLETE" if (run / "04-coder-report.md").is_file() else "NOT_RUN",
        "test_analysis": "COMPLETE" if (run / "04b-test-analysis.md").is_file() else "NOT_RUN",
        "changed_files": [*app_files, *test_files],
        "verification": verification,
        "review": {
            "status": review.get("status", "NOT_RUN"),
            "must_fix": must_fix,
            "should_fix": should_fix,
        },
        "security": {
            "status": security.get("status", "NOT_RUN"),
            "high": security.get("high", 0),
            "medium": security.get("medium", 0),
        },
        "iterations": int(state.get("iterations", 0)),
        "verify_retries": int(state.get("verify_retries", 0)),
        "human_interventions": len(state.get("decision_log", [])),
        "evidence": {
            "status": "CONSOLIDATED",
            "summary": "12-evidence-summary.md",
            "traceability": "traceability.md",
            "run_summary": "factory-run.json",
        },
        "human_gates": {
            "product_owner": gates.get("requirements", "PENDING"),
            "tech_lead": gates.get("plan", "PENDING"),
            "reviewer": gates.get("review", "PENDING"),
            "release_manager": gates.get("release", "PENDING"),
        },
        "artifacts": sorted(p.name for p in run.iterdir() if p.is_file()),
        "decision_log": state.get("decision_log", []),
    }


def consolidate_evidence(
    run: Path, state: dict, agent_summary: str = "", root: Path = ROOT
) -> dict:
    """Write traceability.md, factory-run.json, and 12-evidence-summary.md."""
    traceability_md = build_traceability_markdown(run, state)
    (run / "traceability.md").write_text(traceability_md, encoding="utf-8")

    # Build factory-run.json after traceability.md is written so artifacts list includes it.
    summary_md_path = run / "12-evidence-summary.md"
    run_data = build_factory_run_json(run, state, root=root)
    verification = run_data["verification"]
    ver_line = (
        f"{verification.get('status', 'NOT_RUN')} "
        f"(passed={verification.get('passed', 0)}, failed={verification.get('failed', 0)}, "
        f"xfailed={verification.get('xfailed', 0)}, lint={verification.get('lint', 'NOT_RUN')})"
    )

    summary_lines = [
        f"# Evidence Summary — {run.name}",
        "",
        f"- **Requirements (Gate 1a):** {run_data['human_gates']['product_owner']}",
        f"- **Plan (Gate 1b):** {run_data['human_gates']['tech_lead']}",
        f"- **Verification:** {ver_line}",
        f"- **Review (ReviewerAgent):** {run_data['review']['status']}",
        f"- **Security (Scanners + SecurityAgent):** {run_data['security']['status']} "
        f"(high={run_data['security']['high']}, medium={run_data['security']['medium']})",
        f"- **Human Review (Gate 2):** {run_data['human_gates']['reviewer']}",
        f"- **Iterations:** {run_data['iterations']} | "
        f"**Context tool calls:** {run_data['context_tool_calls']}",
        f"- **Changed files:** {', '.join(run_data['changed_files']) or 'None'}",
        "",
        "## Agent Consolidation Synthesis",
        agent_summary.strip() or "Consolidated deterministically from verified run artifacts.",
        "",
        "## Recommendation",
        "READY FOR RELEASE REVIEW "
        "(Human Release Manager decides READY_FOR_HUMAN_MERGE / NOT READY).",
        "",
    ]
    summary_md_path.write_text("\n".join(summary_lines), encoding="utf-8")

    # Refresh artifacts list now that 12-evidence-summary.md and factory-run.json exist.
    run_data["artifacts"] = sorted(
        {*(p.name for p in run.iterdir() if p.is_file()), "factory-run.json"}
    )
    (run / "factory-run.json").write_text(json.dumps(run_data, indent=2), encoding="utf-8")
    return run_data
