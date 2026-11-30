"""Deterministic security scanners (Semgrep SAST, pip-audit SCA, secret scan)."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

from scripts.secret_scan import scan_repo_secrets

REPO_ROOT = Path(__file__).resolve().parents[1]
SEMGREP_RULES = REPO_ROOT / ".semgrep" / "campusflow-rules.yml"
SCAN_TARGETS = ["campusflow", "factory_app", "scripts"]


def _semgrep_command() -> list[str] | None:
    binary = shutil.which("semgrep")
    if binary:
        return [binary]
    uv = shutil.which("uv")
    if uv:
        return [uv, "tool", "run", "--python", "3.12", "semgrep"]
    return None


def run_semgrep_scan(root: Path = REPO_ROOT) -> dict:
    cmd_prefix = _semgrep_command()
    if cmd_prefix is None:
        return {
            "tool": "semgrep",
            "status": "ERROR",
            "error": "semgrep executable not found",
            "high": 0,
            "medium": 0,
            "findings": [],
        }
    rules_path = root / ".semgrep" / "campusflow-rules.yml"
    cmd = [*cmd_prefix, "scan", "--config", str(rules_path), "--json", "--quiet", *SCAN_TARGETS]
    completed = subprocess.run(
        cmd, cwd=root, text=True, capture_output=True, timeout=180, check=False
    )
    try:
        payload = json.loads(completed.stdout) if completed.stdout.strip() else {}
    except json.JSONDecodeError:
        payload = {}
    raw_findings = payload.get("results", [])
    findings = []
    high = 0
    medium = 0
    for item in raw_findings:
        sev = str(item.get("extra", {}).get("severity", "INFO")).upper()
        mapped = "HIGH" if sev == "ERROR" else "MEDIUM" if sev == "WARNING" else "LOW"
        if mapped == "HIGH":
            high += 1
        elif mapped == "MEDIUM":
            medium += 1
        findings.append({
            "rule": item.get("check_id", "semgrep"),
            "severity": mapped,
            "file": item.get("path", ""),
            "line": item.get("start", {}).get("line", 0),
            "message": item.get("extra", {}).get("message", "").strip(),
        })
    errors = payload.get("errors", [])
    ok = completed.returncode == 0 and high == 0 and not errors
    return {
        "tool": "semgrep",
        "status": "PASS" if ok else "FAIL" if high > 0 else "ERROR",
        "high": high,
        "medium": medium,
        "findings": findings,
        "stderr": completed.stderr[-1000:] if not ok else "",
    }


def run_pip_audit_scan(root: Path = REPO_ROOT) -> dict:
    cmd = [sys.executable, "-m", "pip_audit", "--format", "json"]
    completed = subprocess.run(
        cmd, cwd=root, text=True, capture_output=True, timeout=120, check=False
    )
    try:
        payload = json.loads(completed.stdout) if completed.stdout.strip() else {}
    except json.JSONDecodeError:
        payload = {}
    dependencies = payload.get("dependencies", []) if isinstance(payload, dict) else []
    findings = []
    for dep in dependencies:
        for vuln in dep.get("vulns", []):
            findings.append({
                "package": dep.get("name"),
                "version": dep.get("version"),
                "id": vuln.get("id"),
                "fix_versions": vuln.get("fix_versions", []),
                "description": (vuln.get("description") or "")[:300],
            })
    if completed.returncode == 0 and not findings:
        status = "PASS"
    elif findings:
        status = "FAIL"
    else:
        status = "ERROR"
    return {
        "tool": "pip-audit",
        "status": status,
        "vulnerabilities": len(findings),
        "findings": findings,
        "stderr": completed.stderr[-1000:] if status == "ERROR" else "",
    }


def run_all_security_scans(root: Path = REPO_ROOT) -> dict:
    """Run Secret Scan, Semgrep SAST, and pip-audit SCA deterministically."""
    secrets = scan_repo_secrets(root)
    semgrep = run_semgrep_scan(root)
    sca = run_pip_audit_scan(root)

    high = len(secrets["findings"]) + semgrep["high"] + sca["vulnerabilities"]
    medium = semgrep["medium"]
    blocking = (not secrets["ok"]) or (semgrep["status"] != "PASS") or (sca["status"] == "FAIL")
    return {
        "blocking": blocking,
        "high": high,
        "medium": medium,
        "secrets": secrets,
        "semgrep": semgrep,
        "pip_audit": sca,
    }
