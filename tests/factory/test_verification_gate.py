"""Deterministic verification gate and anti-tampering tests."""

from factory_app.verification_gate import capture_baseline_snapshot, check_anti_tampering


def _make_repo(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "tests" / "product").mkdir(parents=True)
    (tmp_path / "docs" / "REQUIREMENTS.md").write_text("FR-01\n", encoding="utf-8")
    (tmp_path / "docs" / "SPEC.md").write_text("SPEC\n", encoding="utf-8")
    (tmp_path / "tests" / "product" / "test_a.py").write_text(
        "import pytest\n\n"
        "@pytest.mark.xfail(reason='CR-003', strict=True)\n"
        "def test_dup():\n    assert False\n\n"
        "def test_ok():\n    assert True\n",
        encoding="utf-8",
    )
    return tmp_path


def test_anti_tampering_detects_modified_requirements(tmp_path):
    root = _make_repo(tmp_path)
    snap = capture_baseline_snapshot(root)
    (root / "docs" / "REQUIREMENTS.md").write_text("FR-01 modified\n", encoding="utf-8")
    errors = check_anti_tampering(snap, root)
    assert any("REQUIREMENTS.md" in e for e in errors)


def test_anti_tampering_detects_deleted_or_weakened_tests(tmp_path):
    root = _make_repo(tmp_path)
    snap = capture_baseline_snapshot(root)
    (root / "tests" / "product" / "test_a.py").write_text(
        "import pytest\n\n"
        "@pytest.mark.xfail(reason='CR-003', strict=True)\n"
        "def test_dup():\n    assert False\n",
        encoding="utf-8",
    )
    errors = check_anti_tampering(snap, root)
    assert any("test_ok" in e for e in errors)


def test_anti_tampering_allows_xfail_removal_only_when_authorized(tmp_path):
    root = _make_repo(tmp_path)
    snap = capture_baseline_snapshot(root)
    (root / "tests" / "product" / "test_a.py").write_text(
        "def test_dup():\n    assert True\n\ndef test_ok():\n    assert True\n",
        encoding="utf-8",
    )
    assert check_anti_tampering(snap, root, allow_xfail_removal=False)
    assert check_anti_tampering(snap, root, allow_xfail_removal=True) == []
