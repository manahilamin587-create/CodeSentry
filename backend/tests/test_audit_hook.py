import hashlib

import pytest

from app import db, main
from app.ai.fixer import Proposal
from app.audit import store

ORIGINAL = "def add(a, b):\n    return a + b\n"
TESTS = "from calc import add\n\n\ndef test_add():\n    assert add(2, 3) == 5\n"
SAFE_FIX = "def add(a, b):\n    result = a + b\n    return result"


@pytest.fixture(autouse=True)
def temp_dbs(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")
    db.init_db()
    monkeypatch.setattr(store, "DB_PATH", tmp_path / "audit.db")
    store.init_audit_table()


def make_pid(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "calc.py").write_text(ORIGINAL, encoding="utf-8")
    (project / "test_calc.py").write_text(TESTS, encoding="utf-8")
    text = (project / "calc.py").read_text(encoding="utf-8")
    proposal = Proposal(
        finding_id="t-1",
        file="calc.py",
        start_line=1,
        end_line=2,
        note="test",
        original_block="def add(a, b):\n    return a + b",
        fixed_block=SAFE_FIX,
        diff="--- a/calc.py\n+++ b/calc.py\n",
        file_sha256=hashlib.sha256(text.encode("utf-8")).hexdigest(),
    )
    return db.save_proposal(str(project), "{}", proposal.model_dump_json())


def records():
    return sorted(store.list_records(), key=lambda r: r["record_id"])


def test_reject_is_recorded(tmp_path):
    pid = make_pid(tmp_path)
    main.reject(pid)
    [r] = records()
    assert r["decision"] == "rejected"
    assert r["finding_id"] == "t-1"
    assert r["file"] == "calc.py"
    assert r["test_result"] == "not-run"
    assert r["diff_hash"] == hashlib.sha256(b"--- a/calc.py\n+++ b/calc.py\n").hexdigest()


def test_approve_test_and_rollback_are_recorded_in_order(tmp_path):
    pid = make_pid(tmp_path)
    main.approve(pid)
    main.test_proposal(pid)
    main.rollback(pid)
    got = [(r["decision"], r["test_result"]) for r in records()]
    assert got == [
        ("approved", "not-run"),
        ("approved", "pass"),
        ("rolled-back", "not-run"),
    ]


def test_a_broken_audit_trail_never_blocks_the_developer(tmp_path, monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("audit down")

    monkeypatch.setattr(main.audit_service, "create", boom)
    pid = make_pid(tmp_path)
    result = main.approve(pid)
    assert result.status == "applied"