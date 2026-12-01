import hashlib

import pytest
from fastapi import HTTPException

from app import db, main
from app.ai.fixer import Proposal
from app.audit import store
from app.scanners import ruff_scanner

SOURCE = "import os\n\n\ndef add(a, b):\n    return a + b\n"
TWO_IMPORTS = "import os\nimport sys\n\n\ndef add(a, b):\n    return a + b\n"

@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")
    db.init_db()
    monkeypatch.setattr(store, "DB_PATH", tmp_path / "audit.db")
    store.init_audit_table()


def make(tmp_path, fixed_block, tool=None, source=SOURCE, pick=""):
    project = tmp_path / "project"
    project.mkdir()
    (project / "calc.py").write_text(source, encoding="utf-8")
    finding = next(
        f for f in ruff_scanner.scan(project)
        if f.rule_id == "F401" and pick in f.message
    )
    if tool:
        finding = finding.model_copy(update={"tool": tool})
    text = (project / "calc.py").read_text(encoding="utf-8")
    proposal = Proposal(
        finding_id=finding.id,
        file=finding.file,
        start_line=1,
        end_line=1,
        note="test",
        original_block="import os",
        fixed_block=fixed_block,
        diff="",
        file_sha256=hashlib.sha256(text.encode("utf-8")).hexdigest(),
    )
    return db.save_proposal(str(project), finding.model_dump_json(), proposal.model_dump_json())


def test_fix_that_removes_the_problem_is_verified(tmp_path):
    pid = make(tmp_path, fixed_block="")
    main.approve(pid)
    result = main.verify(pid)
    assert result.checked is True
    assert result.resolved is True
    assert "gone" in result.message


def test_fix_that_keeps_the_problem_is_not_verified(tmp_path):
    pid = make(tmp_path, fixed_block="import os  # still unused")
    main.approve(pid)
    result = main.verify(pid)
    assert result.checked is True
    assert result.resolved is False
    assert "still reported" in result.message


def test_removing_one_import_is_verified_even_if_another_moves_up(tmp_path):
    pid = make(tmp_path, fixed_block="", source=TWO_IMPORTS, pick="os")
    main.approve(pid)
    result = main.verify(pid)
    assert result.resolved is True
    assert len(result.other_findings_in_changed_lines) == 1  # the `sys` import


def test_ai_review_findings_are_not_claimed_as_verified(tmp_path):
    pid = make(tmp_path, fixed_block="", tool="ai-review")
    main.approve(pid)
    result = main.verify(pid)
    assert result.checked is False
    assert result.resolved is None


def test_verify_refused_before_approval(tmp_path):
    pid = make(tmp_path, fixed_block="")
    with pytest.raises(HTTPException) as err:
        main.verify(pid)
    assert err.value.status_code == 409