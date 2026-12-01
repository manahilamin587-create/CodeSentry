import pytest
from fastapi import HTTPException

from app.main import browse, resolve_project
from app.scanners import bandit_scanner, pip_audit_scanner, ruff_scanner
from app.scanners.base import ToolSkipped, normalize_path


def make_project(tmp_path):
    proj = tmp_path / "my lab project"  # space on purpose
    proj.mkdir()
    (proj / "app.py").write_text("def run(x):\n    return eval(x)\n")
    return proj


def test_scan_outside_repo(tmp_path):  # S1
    proj = make_project(tmp_path)
    findings = bandit_scanner.scan(proj)
    assert any(f.rule_id == "B307" and f.file == "app.py" for f in findings)


def test_clean_project_has_no_findings(tmp_path):  # S2
    proj = tmp_path / "clean"
    proj.mkdir()
    (proj / "ok.py").write_text("def add(a: int, b: int) -> int:\n    return a + b\n")
    assert bandit_scanner.scan(proj) == []
    assert ruff_scanner.scan(proj) == []


def test_path_cleanup(tmp_path):
    proj = make_project(tmp_path)
    assert normalize_path(f'"{proj}"') == proj.resolve()
    assert normalize_path(str(proj) + "/") == proj.resolve()


def test_missing_folder(tmp_path):  # S3
    with pytest.raises(HTTPException) as e:
        resolve_project(str(tmp_path / "nope"))
    assert "does not exist" in e.value.detail


def test_path_is_a_file(tmp_path):  # S3
    f = tmp_path / "a.py"
    f.write_text("x = 1\n")
    with pytest.raises(HTTPException) as e:
        resolve_project(str(f))
    assert "is a file" in e.value.detail


def test_no_python_files(tmp_path):  # S3
    (tmp_path / "notes.txt").write_text("hi")
    with pytest.raises(HTTPException) as e:
        resolve_project(str(tmp_path))
    assert "No Python files" in e.value.detail


def test_pip_audit_skipped_without_requirements(tmp_path):
    (tmp_path / "a.py").write_text("x = 1\n")
    with pytest.raises(ToolSkipped):
        pip_audit_scanner.scan(tmp_path)


def test_scan_only_one_file(tmp_path):
    proj = make_project(tmp_path)  # app.py contains eval
    (proj / "other.py").write_text("import os\n")  # unused import
    only_other = ruff_scanner.scan(proj, only_file="other.py")
    assert only_other and all(f.file == "other.py" for f in only_other)
    assert ruff_scanner.scan(proj, only_file="app.py") == []
    assert bandit_scanner.scan(proj, only_file="other.py") == []
    bandit_app = bandit_scanner.scan(proj, only_file="app.py")
    assert any(f.rule_id == "B307" for f in bandit_app)


def test_only_file_cannot_escape_project(tmp_path):
    proj = make_project(tmp_path)
    (tmp_path / "outside.py").write_text("x = 1\n")
    with pytest.raises(ValueError):
        ruff_scanner.scan(proj, only_file="../outside.py")


def test_browse_lists_visible_subfolders(tmp_path):
    for name in ("b", "a", ".git", "node_modules"):
        (tmp_path / name).mkdir()
    (tmp_path / "x.py").write_text("x = 1\n")
    res = browse(str(tmp_path))
    assert res.folders == ["a", "b"]
    assert res.has_python is True
    assert res.parent == str(tmp_path.parent)


def test_browse_missing_folder(tmp_path):
    with pytest.raises(HTTPException):
        browse(str(tmp_path / "nope"))

def test_real_world_layout_skips_venv_and_node_modules(tmp_path):
    proj = tmp_path / "pkg project"
    (proj / "src" / "inventory").mkdir(parents=True)
    (proj / "src" / "inventory" / "__init__.py").write_text("")
    (proj / "src" / "inventory" / "mod.py").write_text("import os\n")
    for skipped in (".venv/Lib/site-packages", "venv/lib", "node_modules/x"):
        folder = proj / skipped
        folder.mkdir(parents=True)
        (folder / "bad.py").write_text("import os\n")
    findings = ruff_scanner.scan(proj) + bandit_scanner.scan(proj)
    assert {f.file for f in findings} == {"src/inventory/mod.py"}