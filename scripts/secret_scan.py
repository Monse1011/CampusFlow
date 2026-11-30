"""Deterministic secret scanner for tracked repository files."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("google_api_key", re.compile(r"AIza[0-9A-Za-z_-]{35}")),
    ("github_token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b")),
    ("github_pat", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("private_key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----")),
    (
        "hardcoded_env_api_key",
        re.compile(
            r"""(?:GEMINI_API_KEY|GOOGLE_API_KEY)\s*=\s*["']([^"'\s]{16,})["']"""
        ),
    ),
]
ALLOWED_PLACEHOLDERS = {
    "YOUR_AI_STUDIO_KEY",
    "TU_API_KEY_DE_AI_STUDIO",
    "EXAMPLE_KEY_NOT_REAL",
}
SCAN_EXTENSIONS = {".py", ".md", ".yaml", ".yml", ".json", ".toml", ".txt", ".sh", ".example"}


def _tracked_files(root: Path) -> list[str]:
    completed = subprocess.run(
        ["git", "ls-files"],
        cwd=root,
        text=True,
        capture_output=True,
        check=False,
    )
    if completed.returncode != 0:
        return []
    return [line.strip() for line in completed.stdout.splitlines() if line.strip()]


def scan_repo_secrets(root: Path = ROOT) -> dict:
    """Scan tracked files for leaked secrets or committed .env files."""
    findings: list[dict] = []
    tracked = _tracked_files(root)
    for rel in tracked:
        name = Path(rel).name
        if (name == ".env" or name.startswith(".env.")) and name != ".env.example":
            findings.append({
                "rule": "tracked_env_file",
                "severity": "HIGH",
                "file": rel,
                "line": 0,
                "detail": "Environment secret file must never be tracked in Git.",
            })
            continue
        path = root / rel
        if not path.is_file() or path.suffix.lower() not in SCAN_EXTENSIONS:
            continue
        try:
            content = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for lineno, line in enumerate(content.splitlines(), start=1):
            for rule, pattern in SECRET_PATTERNS:
                match = pattern.search(line)
                if not match:
                    continue
                captured = match.group(1) if match.lastindex else match.group(0)
                if captured in ALLOWED_PLACEHOLDERS:
                    continue
                findings.append({
                    "rule": rule,
                    "severity": "HIGH",
                    "file": rel,
                    "line": lineno,
                    "detail": f"Matched secret pattern {rule}",
                })
    return {
        "ok": len(findings) == 0,
        "scanned_files": len(tracked),
        "findings": findings,
    }


def main() -> int:
    result = scan_repo_secrets(ROOT)
    print(f"SECRET_SCAN: scanned {result['scanned_files']} tracked files")
    for item in result["findings"]:
        print(f"  [HIGH] {item['file']}:{item['line']} ({item['rule']}) - {item['detail']}")
    print("SECRET_SCAN_STATUS:", "PASS" if result["ok"] else "FAIL")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
