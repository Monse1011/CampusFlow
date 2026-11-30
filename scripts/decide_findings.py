"""Parse review/security findings and record explicit Gate 2 human decisions."""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.approve_gate import GATE_ROLES, PASSED, REQUIRED_EVIDENCE  # noqa: E402

VALID_FINDING_DECISIONS = {"ACCEPTED", "REJECTED", "MODIFIED", "DEFERRED"}
FINDING_LINE_RE = re.compile(
    r"(?im)^(?:[#*\s>-]*)\b(RF-\d+|SEC-\d+)\b\s*(?:\[([^\]]+)\]|[:\-–|]\s*([^:\n|]+))?(.*)$"
)
SEVERITY_RE = re.compile(r"\b(MUST FIX|SHOULD FIX|OPTIONAL|HIGH|MEDIUM|LOW)\b", re.IGNORECASE)
BLOCKING_SEVERITIES = {"MUST FIX", "HIGH"}


def _parse_report_findings(path: Path, source: str) -> list[dict]:
    if not path.is_file():
        return []
    text = path.read_text(encoding="utf-8")
    seen: dict[str, dict] = {}
    for line in text.splitlines():
        match = FINDING_LINE_RE.match(line.strip())
        if not match:
            continue
        fid = match.group(1).upper()
        rest = " ".join(p for p in (match.group(2), match.group(3), match.group(4)) if p).strip()
        sev_match = SEVERITY_RE.search(line)
        severity = sev_match.group(1).upper() if sev_match else (
            "HIGH" if source == "security" else "SHOULD FIX"
        )
        seen[fid] = {
            "id": fid,
            "source": source,
            "severity": severity,
            "summary": rest.lstrip("|-: ").strip()[:220] or fid,
        }
    return list(seen.values())


def extract_findings(run: Path) -> list[dict]:
    """Extract RF-xx and SEC-xx findings from review and security reports."""
    review_file = run / "11-rereview.md" if (run / "11-rereview.md").is_file() else (
        run / "06-review-report.md"
    )
    findings = _parse_report_findings(review_file, "review")
    findings.extend(_parse_report_findings(run / "07-security-report.md", "security"))
    # Include rereview security findings if 11-rereview.md contains SEC-* IDs.
    if review_file.name == "11-rereview.md":
        existing = {f["id"] for f in findings}
        for item in _parse_report_findings(review_file, "security"):
            if item["id"].startswith("SEC-") and item["id"] not in existing:
                findings.append(item)

    deduped: dict[str, dict] = {}
    for item in findings:
        deduped[item["id"]] = item
    return list(deduped.values())


def record_finding_decisions(
    run: Path,
    by: str,
    decisions: dict[str, tuple[str, str]],
    overall_reason: str = "",
) -> Path:
    """Validate and record Gate 2 human decisions per finding."""
    if not by.strip():
        raise SystemExit("Human Reviewer name is required")
    state_path = run / "factory-state.json"
    if not state_path.is_file():
        raise SystemExit(f"Run not found: {run.name}")
    state = json.loads(state_path.read_text(encoding="utf-8"))

    for prev in ("requirements", "plan"):
        if state["human_gates"][prev] not in PASSED:
            raise SystemExit(f"Gate {prev!r} must be APPROVED/MODIFIED before 'review'")
    missing = [name for name in REQUIRED_EVIDENCE["review"] if not (run / name).is_file()]
    if missing:
        raise SystemExit(f"Cannot decide 'review': missing evidence {missing}")

    findings = extract_findings(run)
    recorded_rows: list[dict] = []
    blocking_fixes: list[str] = []

    for item in findings:
        fid = item["id"]
        if fid not in decisions:
            if item["severity"] in BLOCKING_SEVERITIES:
                raise SystemExit(f"Blocking finding {fid} ({item['severity']}) requires a decision")
            continue
        decision, reason = decisions[fid]
        decision = decision.upper().strip()
        if decision not in VALID_FINDING_DECISIONS:
            raise SystemExit(f"Invalid finding decision for {fid}: {decision}")
        if not reason.strip():
            raise SystemExit(f"Finding {fid} requires a decision reason")
        recorded_rows.append({
            "id": fid,
            "source": item["source"],
            "severity": item["severity"],
            "decision": decision,
            "reason": reason.strip(),
            "summary": item["summary"],
        })
        if decision in {"ACCEPTED", "MODIFIED"}:
            blocking_fixes.append(fid)

    if not findings and not overall_reason.strip():
        raise SystemExit("Provide an overall reason when approving clean review")

    now = datetime.now(timezone.utc).isoformat()
    if blocking_fixes:
        gate_status = "MODIFIED"
        state["blocking_fixes_pending"] = blocking_fixes
        state["fix_phase"] = "coder_fix"
        state["status"] = "FIX_REQUIRED"
    else:
        gate_status = "APPROVED"
        state["blocking_fixes_pending"] = []
        state["fix_phase"] = "done"
        state["status"] = "REVIEW_APPROVED"

    state["human_gates"]["review"] = gate_status
    summary_reason = overall_reason.strip() or (
        "; ".join(f"{r['id']}={r['decision']}" for r in recorded_rows) or "No findings"
    )
    gate_event = {
        "change_id": run.name,
        "gate": "review",
        "decision": gate_status,
        "reason": summary_reason,
        "recorded_by": by.strip(),
        "role": GATE_ROLES["review"],
        "recorded_at": now,
        "finding_decisions": recorded_rows,
    }
    state.setdefault("decision_log", []).append(gate_event)
    state["finding_decisions"] = recorded_rows
    state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")

    lines = [
        f"# Human Review Decisions - {run.name}",
        "",
        f"- **Human Reviewer:** {by.strip()}",
        f"- **Recorded At:** {now}",
        f"- **Gate Decision:** {gate_status}",
        f"- **Pending Fix Findings:** {', '.join(blocking_fixes) if blocking_fixes else 'None'}",
        "",
        "| Finding | Source | Severity | Decision | Reason |",
        "|---|---|---|---|---|",
    ]
    for row in recorded_rows:
        lines.append(
            f"| {row['id']} | {row['source']} | {row['severity']} | "
            f"{row['decision']} | {row['reason']} |"
        )
    if not recorded_rows:
        lines.append(f"| NONE | review+security | - | APPROVED | {summary_reason} |")

    md_path = run / "08-human-review-decisions.md"
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    (run / "human-review-decision.json").write_text(
        json.dumps(gate_event, indent=2), encoding="utf-8"
    )
    return md_path


def main() -> int:
    if len(sys.argv) < 4:
        raise SystemExit(
            'Usage: python scripts/decide_findings.py CR-001 "Osmar" "RF-01=ACCEPTED:fix it" ...'
        )
    change_id = sys.argv[1].upper()
    by = sys.argv[2]
    decisions: dict[str, tuple[str, str]] = {}
    overall = ""
    for arg in sys.argv[3:]:
        if "=" in arg and ":" in arg:
            left, reason = arg.split(":", 1)
            fid, decision = left.split("=", 1)
            decisions[fid.strip().upper()] = (decision.strip().upper(), reason.strip())
        else:
            overall = f"{overall} {arg}".strip()
    path = record_finding_decisions(ROOT / "runs" / change_id, by, decisions, overall)
    print(f"Recorded Gate 2 decisions -> {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
