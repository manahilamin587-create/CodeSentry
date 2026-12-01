"""Fix flow -> audit trail. Expected results (S10/S11 in the real flow):
reject   -> 1 record  decision=rejected,    test_result=not-run
approve  -> 1 record  decision=approved,    test_result=not-run
test     -> 1 record  decision=approved,    test_result=pass | fail | no-tests
rollback -> 1 record  decision=rolled-back
All records verify as ok; altering one is detected and named.
An audit failure never blocks the user's action.
"""
import hashlib

from app import db, main
from app.ai.fixer import Proposal
from app.audit import service, store
from app.models.finding import Finding

from tests.test_fix_flow import (  # reuse Member 2's helpers and DB fixture
    BAD_FIX, SAFE_FIX, make_project, temp_db,  # noqa: F401
)

FINDING = Finding(
    id="bandit-B999-calc.py-1", tool="bandit", rule_id="B999", category="security",
    severity="HIGH", file="calc.py", line=1, message="test finding", code_snippet="",
)


def make_proposal(project, fixed_block):
    """Like Member 2's helper, but with a real finding (the app always has one)."""
    source = (project / "calc.py").read_text(encoding="utf-8")
    proposal = Proposal(
        finding_id=FINDING.id, file="calc.py", start_line=1, end_line=2, note="test",
        original_block="def add(a, b):\n    return a + b", fixed_block=fixed_block,
        diff="--- a/calc.py\n+++ b/calc.py\n-return a + b\n+return a - b",
        file_sha256=hashlib.sha256(source.encode("utf-8")).hexdigest(),
    )
    return db.save_proposal(str(project), FINDING.model_dump_json(), proposal.model_dump_json())


def records():
    return store.list_records()


def test_reject_is_recorded(tmp_path):
    pid = make_proposal(make_project(tmp_path), SAFE_FIX)
    main.reject(pid)
    assert [(r["decision"], r["test_result"]) for r in records()] == [("rejected", "not-run")]


def test_approve_then_test_pass_is_recorded_and_verifies(tmp_path):
    pid = make_proposal(make_project(tmp_path), SAFE_FIX)
    main.approve(pid)
    main.test_proposal(pid)
    got = [(r["decision"], r["test_result"]) for r in records()]
    assert got == [("approved", "not-run"), ("approved", "pass")]
    assert all(r["chain_status"] == "stored" for r in records())
    assert service.verify_all().ok is True


def test_failed_tests_and_rollback_are_recorded(tmp_path):
    pid = make_proposal(make_project(tmp_path), BAD_FIX)
    main.approve(pid)
    main.test_proposal(pid)
    main.rollback(pid)
    got = [(r["decision"], r["test_result"]) for r in records()]
    assert got == [("approved", "not-run"), ("approved", "fail"), ("rolled-back", "not-run")]


def test_no_tests_is_recorded_as_no_tests(tmp_path):
    pid = make_proposal(make_project(tmp_path, with_tests=False), SAFE_FIX)
    main.approve(pid)
    main.test_proposal(pid)
    assert records()[-1]["test_result"] == "no-tests"


def test_tampering_with_a_flow_record_is_named(tmp_path):
    pid = make_proposal(make_project(tmp_path), SAFE_FIX)
    main.approve(pid)
    main.test_proposal(pid)
    store.tamper_record(2)
    report = service.verify_all()
    assert report.ok is False and report.mismatches == [2]


def test_audit_failure_never_blocks_the_user(tmp_path, monkeypatch):
    def boom(rec):
        raise RuntimeError("database locked")
    monkeypatch.setattr(service, "create", boom)
    pid = make_proposal(make_project(tmp_path), SAFE_FIX)
    assert main.approve(pid).status == "applied"