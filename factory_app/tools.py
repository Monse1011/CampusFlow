from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
READABLE_ROOTS = {"docs", "change_requests", "campusflow", "tests", "runs"}
BINARY_SUFFIXES = {".db", ".png", ".jpg", ".jpeg", ".zip", ".pdf", ".pyc"}
TEST_DEF_RE = re.compile(r"^\s*(?:async\s+)?def\s+(test_[a-zA-Z0-9_]+)\s*\(", re.MULTILINE)


def _safe_repo_path(relative_path: str) -> Path:
    candidate = (REPO_ROOT / relative_path).resolve()
    if REPO_ROOT not in candidate.parents and candidate != REPO_ROOT:
        raise ValueError("path escapes repository")
    return candidate


def _is_hidden(rel: Path) -> bool:
    return any(part.startswith(".") for part in rel.parts)


def _validate_write_path(
    relative_path: str, allowed_prefixes: tuple[tuple[str, ...], ...], *, test_only: bool = False
) -> tuple[Path | None, str | None]:
    clean = relative_path.strip().lstrip("/")
    if not clean:
        return None, "relative_path is required"
    try:
        path = _safe_repo_path(clean)
    except ValueError as exc:
        return None, str(exc)
    rel = path.relative_to(REPO_ROOT)
    if _is_hidden(rel):
        return None, "hidden paths are not writable"
    if not any(rel.parts[: len(prefix)] == prefix for prefix in allowed_prefixes):
        return None, f"write not allowed for {rel.as_posix()!r}"
    if path.suffix != ".py":
        return None, "only .py files are writable by this tool"
    if test_only and not path.name.startswith("test_"):
        return None, "test files must start with 'test_'"
    return path, None


def list_repo_files(prefix: str = "") -> dict:
    """List files under an allowlisted read-only area."""
    prefix = prefix.strip().strip("/")
    if prefix:
        top = prefix.split("/", 1)[0]
        if top not in READABLE_ROOTS:
            return {"ok": False, "error": f"read not allowed under {top!r}"}
        try:
            root = _safe_repo_path(prefix)
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}
    else:
        root = REPO_ROOT
    if not root.exists():
        return {"ok": False, "error": "path does not exist"}
    items = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(REPO_ROOT)
        if not prefix and rel.parts[0] not in READABLE_ROOTS:
            continue
        if _is_hidden(rel):
            continue
        items.append(str(rel))
    return {"ok": True, "files": items[:250]}


def read_repo_file(relative_path: str) -> dict:
    """Read UTF-8 text from an allowlisted repository area."""
    try:
        path = _safe_repo_path(relative_path)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    rel = path.relative_to(REPO_ROOT)
    if not rel.parts or rel.parts[0] not in READABLE_ROOTS or _is_hidden(rel):
        return {"ok": False, "error": "read not allowed for this path"}
    if not path.is_file():
        return {"ok": False, "error": "file does not exist"}
    if path.suffix.lower() in BINARY_SUFFIXES:
        return {"ok": False, "error": "binary file not supported"}
    text = path.read_text(encoding="utf-8")
    if len(text) > 40_000:
        text = text[:40_000] + "\n...[TRUNCATED]..."
    return {"ok": True, "path": str(rel), "content": text}


def search_repo_text(query: str, prefix: str = "") -> dict:
    """Search UTF-8 text inside allowlisted directories without reading the whole repo."""
    needle = query.strip()
    if not needle:
        return {"ok": False, "error": "query is required"}
    listed = list_repo_files(prefix)
    if not listed["ok"]:
        return listed
    matches: list[dict] = []
    lowered = needle.lower()
    for rel in listed["files"]:
        path = REPO_ROOT / rel
        if path.suffix.lower() in BINARY_SUFFIXES:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for lineno, line in enumerate(text.splitlines(), start=1):
            if lowered in line.lower():
                matches.append({"file": rel, "line": lineno, "text": line[:200]})
                if len(matches) >= 50:
                    return {"ok": True, "matches": matches, "truncated": True}
    return {"ok": True, "matches": matches, "truncated": False}


def inspect_git_diff(base_ref: str = "") -> dict:
    """Inspect bounded git status and diff for campusflow/ and tests/product/."""
    scope = ["--", "campusflow", "tests/product"]
    status = subprocess.run(
        ["git", "status", "--short", *scope],
        cwd=REPO_ROOT,
        text=True,
        capture_output=True,
        timeout=30,
        check=False,
    )
    diff_cmd = ["git", "diff"]
    if base_ref.strip() and re.fullmatch(r"[A-Za-z0-9_./~^-]+", base_ref.strip()):
        diff_cmd.append(base_ref.strip())
    diff_cmd.extend(scope)
    diff = subprocess.run(
        diff_cmd,
        cwd=REPO_ROOT,
        text=True,
        capture_output=True,
        timeout=30,
        check=False,
    )
    diff_text = diff.stdout
    if len(diff_text) > 30_000:
        diff_text = diff_text[:30_000] + "\n...[DIFF TRUNCATED]..."
    return {
        "ok": diff.returncode == 0,
        "status": status.stdout.strip(),
        "diff": diff_text,
    }


def write_product_file(relative_path: str, content: str) -> dict:
    """Write a Python file inside campusflow/ or tests/product/ only."""
    path, error = _validate_write_path(
        relative_path, (("campusflow",), ("tests", "product"))
    )
    if error or path is None:
        return {"ok": False, "error": error}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return {"ok": True, "path": str(path.relative_to(REPO_ROOT))}


def edit_product_file(relative_path: str, old_text: str, new_text: str) -> dict:
    """Replace an exact snippet inside a Python file in campusflow/ or tests/product/."""
    path, error = _validate_write_path(
        relative_path, (("campusflow",), ("tests", "product"))
    )
    if error or path is None:
        return {"ok": False, "error": error}
    if not path.is_file():
        return {"ok": False, "error": "file does not exist"}
    original = path.read_text(encoding="utf-8")
    occurrences = original.count(old_text)
    if occurrences == 0:
        return {"ok": False, "error": "old_text not found in file"}
    if occurrences > 1:
        return {"ok": False, "error": "old_text matched multiple times; provide more context"}
    updated = original.replace(old_text, new_text, 1)
    path.write_text(updated, encoding="utf-8")
    return {"ok": True, "path": str(path.relative_to(REPO_ROOT))}


def write_product_test_file(relative_path: str, content: str) -> dict:
    """Write a test_*.py file under tests/product/ without deleting existing tests."""
    path, error = _validate_write_path(
        relative_path, (("tests", "product"),), test_only=True
    )
    if error or path is None:
        return {"ok": False, "error": error}
    if path.is_file():
        existing = path.read_text(encoding="utf-8")
        old_tests = set(TEST_DEF_RE.findall(existing))
        new_tests = set(TEST_DEF_RE.findall(content))
        removed = sorted(old_tests - new_tests)
        if removed:
            return {
                "ok": False,
                "error": f"cannot remove existing tests: {removed}",
            }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return {"ok": True, "path": str(path.relative_to(REPO_ROOT))}


def run_baseline_verification() -> dict:
    """Run an allowlisted deterministic baseline. No arbitrary shell input."""
    commands = [
        [sys.executable, "-m", "pytest", "-q"],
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
    ]
    results = []
    all_ok = True
    for command in commands:
        completed = subprocess.run(
            command, cwd=REPO_ROOT, text=True, capture_output=True, timeout=120, check=False
        )
        all_ok = all_ok and completed.returncode == 0
        results.append({
            "command": " ".join(command),
            "returncode": completed.returncode,
            "stdout": completed.stdout[-6000:],
            "stderr": completed.stderr[-3000:],
        })
    return {"ok": all_ok, "results": results}


def read_security_scan_summary(change_id: str) -> dict:
    """Read deterministic security scanner results for a run."""
    cid = change_id.strip().upper()
    if not cid.startswith("CR-"):
        return {"ok": False, "error": "change_id must start with CR-"}
    path = REPO_ROOT / "runs" / cid / "07-security-scans.json"
    if not path.is_file():
        return {"ok": False, "error": "07-security-scans.json has not been generated yet"}
    return {"ok": True, "scans": json.loads(path.read_text(encoding="utf-8"))}


def write_run_evidence(change_id: str, filename: str, content: str) -> dict:
    """Write only evidence files under runs/<CR-ID>/; never product code."""
    if not change_id.startswith("CR-"):
        return {"ok": False, "error": "change_id must start with CR-"}
    if "/" in filename or "\\" in filename or not filename.endswith((".md", ".json", ".txt")):
        return {"ok": False, "error": "invalid evidence filename"}
    folder = REPO_ROOT / "runs" / change_id
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / filename
    path.write_text(content, encoding="utf-8")
    return {"ok": True, "path": str(path.relative_to(REPO_ROOT))}
