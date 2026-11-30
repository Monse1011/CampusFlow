"""Least-privilege tests for bounded factory tools."""

import pytest

from factory_app import tools


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    for folder in ("docs", "change_requests", "campusflow", "tests/product", "runs", "factory_app"):
        (tmp_path / folder).mkdir(parents=True, exist_ok=True)
    (tmp_path / "docs" / "REQUIREMENTS.md").write_text("# reqs", encoding="utf-8")
    (tmp_path / "campusflow" / "service.py").write_text("def ok():\n    return 1\n")
    (tmp_path / "tests" / "product" / "test_sample.py").write_text(
        "def test_existing():\n    assert True\n", encoding="utf-8"
    )
    (tmp_path / ".env").write_text("GOOGLE_API_KEY=secret\n", encoding="utf-8")
    monkeypatch.setattr(tools, "REPO_ROOT", tmp_path)
    return tmp_path


def test_read_tools_block_env_and_path_traversal(sandbox):
    assert not tools.read_repo_file(".env")["ok"]
    assert not tools.read_repo_file("../outside.txt")["ok"]
    assert not tools.list_repo_files("factory_app")["ok"]
    assert tools.read_repo_file("docs/REQUIREMENTS.md")["ok"]


def test_search_repo_text_finds_only_allowlisted_matches(sandbox):
    res = tools.search_repo_text("def ok", "campusflow")
    assert res["ok"]
    assert len(res["matches"]) == 1
    assert res["matches"][0]["file"] == "campusflow/service.py"
    assert not tools.search_repo_text("GOOGLE_API_KEY")["matches"]


def test_coder_write_tools_enforce_scope_allowlist(sandbox):
    assert not tools.write_product_file("docs/REQUIREMENTS.md", "hacked")["ok"]
    assert not tools.write_product_file("factory_app/agents.py", "hacked")["ok"]
    assert not tools.write_product_file(".env", "hacked")["ok"]
    assert not tools.edit_product_file("docs/REQUIREMENTS.md", "# reqs", "# changed")["ok"]
    assert not tools.write_product_file("campusflow/readme.md", "not python")["ok"]

    ok_write = tools.write_product_file("campusflow/helper.py", "VALUE = 42\n")
    assert ok_write["ok"]
    ok_edit = tools.edit_product_file("campusflow/helper.py", "VALUE = 42", "VALUE = 99")
    assert ok_edit["ok"]


def test_test_analyst_cannot_edit_app_or_delete_existing_tests(sandbox):
    assert not tools.write_product_test_file("campusflow/service.py", "def hack(): pass")["ok"]
    assert not tools.write_product_test_file("tests/product/helper.py", "x = 1")["ok"]
    # Deleting an existing test function is rejected.
    shrink = tools.write_product_test_file(
        "tests/product/test_sample.py", "def test_new_only():\n    assert True\n"
    )
    assert not shrink["ok"]
    # Preserving existing test while adding a new one succeeds.
    expand = tools.write_product_test_file(
        "tests/product/test_sample.py",
        "def test_existing():\n    assert True\n\ndef test_added():\n    assert 1 == 1\n",
    )
    assert expand["ok"]
