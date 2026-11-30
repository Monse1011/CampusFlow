"""Deterministic verification gate and anti-tampering checks."""

from __future__ import annotations

import hashlib
import re
import subprocess
import sys
from pathlib import Path

from scripts.secret_scan import scan_repo_secrets

REPO_ROOT = Path(__file__).resolve().parents[1]
PROTECTED_DOCS = (
    "docs/REQUIREMENTS.md",
    "docs/SPEC.md",
    "docs/ARCHITECTURE.md",
    "AGENTS.md",
)
TEST_DEF_RE = re.compile(r"^\s*(?:async\s+)?def\s+(test_[a-zA-Z0-9_]+)\s*\(", re.MULTILINE)
XFAIL_RE = re.compile(r"@pytest\.mark\.xfail\b")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _collect_product_tests(root: Path) -> tuple[dict[str, list[str]], int]:
    tests_dir = root / "tests" / "product"
    by_file: dict[str, list[str]] = {}
    xfails = 0
    if not tests_dir.is_dir():
        return by_file, xfails
    for path in sorted(tests_dir.glob("test_*.py")):
        text = path.read_text(encoding="utf-8")
        rel = path.relative_to(root).as_posix()
        by_file[rel] = TEST_DEF_RE.findall(text)
        xfails += len(XFAIL_RE.findall(text))
    return by_file, xfails


def capture_baseline_snapshot(root: Path = REPO_ROOT) -> dict:
    """Capture protected doc hashes and existing product tests before Coder runs."""
    doc_hashes = {
        rel: _sha256(root / rel)
        for rel in PROTECTED_DOCS
        if (root / rel).is_file()
    }
    product_tests, xfail_count = _collect_product_tests(root)
    return {
        "doc_hashes": doc_hashes,
        "product_tests": product_tests,
        "xfail_count": xfail_count,
    }


def check_anti_tampering(
    snapshot: dict | None,
    root: Path = REPO_ROOT,
    *,
    allow_xfail_removal: bool = False,
    allow_test_replacement: bool = False,
) -> list[str]:
    """Detect forbidden edits to requirements/spec or weakened/deleted tests."""
    if not snapshot:
        return []
    errors: list[str] = []
    for rel, expected_hash in snapshot.get("doc_hashes", {}).items():
        path = root / rel
        if not path.is_file():
            errors.append(f"Protected file deleted: {rel}")
        elif _sha256(path) != expected_hash:
            errors.append(f"Protected document modified by agent: {rel}")

    current_tests, current_xfails = _collect_product_tests(root)
    for rel, expected_names in snapshot.get("product_tests", {}).items():
        if rel not in current_tests:
            errors.append(f"Existing test file deleted: {rel}")
            continue
        missing = sorted(set(expected_names) - set(current_tests[rel]))
        if missing:
            if allow_test_replacement and len(current_tests[rel]) >= len(expected_names):
                continue
            errors.append(f"Existing tests deleted in {rel}: {missing}")

    baseline_xfails = int(snapshot.get("xfail_count", 0))
    if current_xfails > baseline_xfails:
        errors.append(
            f"Tests weakened: xfail count increased from {baseline_xfails} to {current_xfails}"
        )
    elif current_xfails < baseline_xfails and not allow_xfail_removal:
        errors.append(
            f"xfail marker removed unexpectedly ({baseline_xfails} -> {current_xfails})"
        )
    return errors


def parse_pytest_counts(output: str) -> dict[str, int]:
    """Extract pytest summary counts from stdout."""
    counts = {"passed": 0, "failed": 0, "errors": 0, "xfailed": 0, "skipped": 0}
    for key in counts:
        matches = re.findall(rf"(\d+)\s+{key}\b", output)
        if matches:
            counts[key] = int(matches[-1])
    return counts


def run_verification_gate(
    run: Path,
    state: dict,
    root: Path = REPO_ROOT,
    *,
    output_filename: str = "05-verification.txt",
) -> dict:
    """Run deterministic checks (anti-tampering, pytest, ruff, secret_scan)."""
    plan_path = run / "02-plan.md"
    plan_text = plan_path.read_text(encoding="utf-8") if plan_path.is_file() else ""
    allow_xfail_removal = state.get("change_id") == "CR-003" or "xfail" in plan_text.lower()
    allow_test_replacement = state.get("human_gates", {}).get("requirements") == "MODIFIED"

    tamper_errors = check_anti_tampering(
        state.get("baseline_snapshot"),
        root=root,
        allow_xfail_removal=allow_xfail_removal,
        allow_test_replacement=allow_test_replacement,
    )

    commands = [
        ("pytest", [sys.executable, "-m", "pytest", "-q"]),
        (
            "ruff",
            [
                sys.executable,
                "-m",
                "ruff",
                "check",
                "campusflow",
                "tests",
                "factory_app",
                "scripts",
            ],
        ),
    ]
    sections: list[str] = []
    cmd_status: dict[str, bool] = {}
    pytest_output = ""
    for label, cmd in commands:
        completed = subprocess.run(
            cmd, cwd=root, text=True, capture_output=True, timeout=120, check=False
        )
        ok = completed.returncode == 0
        cmd_status[label] = ok
        if label == "pytest":
            pytest_output = f"{completed.stdout}\n{completed.stderr}"
        sections.append(
            f"$ {' '.join(cmd)}\nreturncode={completed.returncode}\n"
            f"{completed.stdout.strip()}\n{completed.stderr.strip()}".strip()
        )

    secrets = scan_repo_secrets(root)
    cmd_status["secret_scan"] = secrets["ok"]
    sections.append(
        f"$ secret_scan ({secrets['scanned_files']} tracked files)\n"
        f"ok={secrets['ok']} findings={len(secrets['findings'])}"
    )

    if tamper_errors:
        sections.append("ANTI_TAMPERING_ERRORS:\n" + "\n".join(f"- {e}" for e in tamper_errors))
    else:
        sections.append("ANTI_TAMPERING: PASS")

    counts = parse_pytest_counts(pytest_output)
    all_passed = (
        not tamper_errors
        and cmd_status.get("pytest", False)
        and cmd_status.get("ruff", False)
        and cmd_status.get("secret_scan", False)
    )
    status = "PASS" if all_passed else "FAIL"
    sections.append(f"VERIFICATION_GATE: {status}")

    report_text = "\n\n".join(sections) + "\n"
    (run / output_filename).write_text(report_text, encoding="utf-8")

    return {
        "status": status,
        "tests": counts["passed"] + counts["failed"] + counts["errors"] + counts["xfailed"],
        "passed": counts["passed"],
        "failed": counts["failed"] + counts["errors"],
        "xfailed": counts["xfailed"],
        "lint": "PASS" if cmd_status.get("ruff") else "FAIL",
        "secret_scan": "PASS" if cmd_status.get("secret_scan") else "FAIL",
        "tamper_errors": tamper_errors,
        "report_file": output_filename,
    }
