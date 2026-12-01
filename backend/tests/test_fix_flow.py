import subprocess
import hashlib

import pytest
from fastapi import HTTPException

from app import db, main
from app.ai.fixer import Proposal
from app.audit import store
from app.runner.test_runner import run_tests

ORIGINAL = "def add(a, b):\n    return a + b\n"
TESTS = "from calc import add\n\n\ndef test_add():\n    assert add(2, 3) == 5\n"
SAFE_FIX = "def add(a, b):\n    result = a + b\n    return result"
BAD_FIX = "def add(a, b):\n    return a - b"


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")
    db.init_db()
    monkeypatch.setattr(store, "DB_PATH", tmp_path / "audit.db")
    store.init_audit_table()


def make_project(tmp_path, with_tests=True):
    project = tmp_path / "project"
    project.mkdir()
    (project / "calc.py").write_text(ORIGINAL, encoding="utf-8")
    if with_tests:
        (project / "test_calc.py").write_text(TESTS, encoding="utf-8")
    return project


def make_proposal(project, fixed_block):
    source = (project / "calc.py").read_text(encoding="utf-8")
    proposal = Proposal(
        finding_id="t-1",
        file="calc.py",
        start_line=1,
        end_line=2,
        note="test",
        original_block="def add(a, b):\n    return a + b",
        fixed_block=fixed_block,
        diff="",
        file_sha256=hashlib.sha256(source.encode("utf-8")).hexdigest(),
    )
    return db.save_proposal(str(project), "{}", proposal.model_dump_json())


def read(project):
    return (project / "calc.py").read_text(encoding="utf-8")


def test_safe_fix_passes_tests(tmp_path):  # S4, S7
    project = make_project(tmp_path)
    pid = make_proposal(project, SAFE_FIX)

    result = main.approve(pid)
    assert result.status == "applied"
    assert "result = a + b" in read(project)

    report = main.test_proposal(pid)
    assert report.status == "tested-pass"
    assert report.regression is False
    assert report.before.status == "passed"
    assert main.read_proposal(pid).status == "tested-pass"


def test_breaking_fix_is_flagged_then_rolled_back(tmp_path):  # S8
    project = make_project(tmp_path)
    pid = make_proposal(project, BAD_FIX)
    main.approve(pid)

    report = main.test_proposal(pid)
    assert report.status == "tested-fail"
    assert report.regression is True

    result = main.rollback(pid)
    assert result.status == "rolled-back"
    assert read(project) == ORIGINAL
    assert run_tests(str(project)).status == "passed"


def test_project_without_tests_is_never_called_verified(tmp_path):  # S9
    project = make_project(tmp_path, with_tests=False)
    pid = make_proposal(project, SAFE_FIX)
    main.approve(pid)

    report = main.test_proposal(pid)
    assert report.status == "applied"
    assert "NOT verified" in report.message


def test_stale_file_is_refused(tmp_path):  # S5
    project = make_project(tmp_path)
    pid = make_proposal(project, SAFE_FIX)
    edited = ORIGINAL + "# edited by hand\n"
    (project / "calc.py").write_text(edited, encoding="utf-8")

    with pytest.raises(HTTPException) as err:
        main.approve(pid)
    assert err.value.status_code == 409
    assert read(project) == edited
    assert main.read_proposal(pid).status == "pending"


def test_reject_changes_nothing_and_cannot_repeat(tmp_path):  # S6
    project = make_project(tmp_path)
    pid = make_proposal(project, SAFE_FIX)

    assert main.reject(pid).status == "rejected"
    assert read(project) == ORIGINAL

    for action in (main.reject, main.approve):
        with pytest.raises(HTTPException) as err:
            action(pid)
        assert err.value.status_code == 409


def test_cannot_test_before_approval(tmp_path):
    project = make_project(tmp_path)
    pid = make_proposal(project, SAFE_FIX)
    with pytest.raises(HTTPException) as err:
        main.test_proposal(pid)
    assert err.value.status_code == 409


def test_rollback_refused_if_file_edited_after_fix(tmp_path):
    project = make_project(tmp_path)
    pid = make_proposal(project, SAFE_FIX)
    main.approve(pid)
    (project / "calc.py").write_text(read(project) + "# my own edit\n", encoding="utf-8")

    with pytest.raises(HTTPException) as err:
        main.rollback(pid)
    assert err.value.status_code == 409
    assert "# my own edit" in read(project)


def test_cannot_roll_back_twice(tmp_path):
    project = make_project(tmp_path)
    pid = make_proposal(project, SAFE_FIX)
    main.approve(pid)
    main.rollback(pid)

    with pytest.raises(HTTPException) as err:
        main.rollback(pid)
    assert err.value.status_code == 409

def git(project, *args):
    return subprocess.run(
        ["git", *args], cwd=project, capture_output=True, text=True, check=True
    ).stdout.strip()


def test_commit_creates_branch_and_commit(tmp_path):
    project = make_project(tmp_path)
    git(project, "init")
    git(project, "config", "user.email", "t@example.com")
    git(project, "config", "user.name", "T")
    git(project, "add", ".")
    git(project, "commit", "-m", "initial")

    pid = make_proposal(project, SAFE_FIX)
    main.approve(pid)
    main.test_proposal(pid)
    result = main.commit(pid)

    assert result.branch == f"codesentry/fix-{pid}"
    assert git(project, "branch", "--show-current") == result.branch
    assert "CodeSentry" in git(project, "log", "-1", "--format=%s")
    assert git(project, "status", "--porcelain", "--untracked-files=no") == ""


def test_commit_refused_when_not_a_git_repo(tmp_path):
    project = make_project(tmp_path)
    pid = make_proposal(project, SAFE_FIX)
    main.approve(pid)

    with pytest.raises(HTTPException) as err:
        main.commit(pid)
    assert err.value.status_code == 409
    assert "Git" in err.value.detail


def test_commit_refused_when_tests_failed(tmp_path):
    project = make_project(tmp_path)
    pid = make_proposal(project, BAD_FIX)
    main.approve(pid)
    main.test_proposal(pid)

    with pytest.raises(HTTPException) as err:
        main.commit(pid)
    assert err.value.status_code == 409