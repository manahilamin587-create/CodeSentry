import hashlib
import json

import pytest
from fastapi import HTTPException

from app import main
from app.ai.fixer import Proposal
from app.audit import store
from app.audit.record import AuditRecord
from app.certificate import build_certificate
from app.models.finding import Category, Finding, Severity

ORIGINAL = "def f():\n    SECRET_ORIGINAL_LINE = 1\n    return 1 / 0\n"
FIXED = "def f():\n    return 0\n"
DIFF = "--- a/a.py\n+++ b/a.py\n-    return 1 / 0\n+    return 0"


def _proposal():
    return Proposal(
        finding_id="f1", file="a.py", start_line=1, end_line=3, note="n",
        original_block=ORIGINAL, fixed_block=FIXED, diff=DIFF, file_sha256="x",
    )


def _finding():
    return Finding(
        id="f1", tool="ruff", category=Category.BUG, rule_id="X", severity=Severity.HIGH,
        file="a.py", line=3, message="m", code_snippet="return 1 / 0",
    )


def _row(status="tested-pass"):
    test = {"status": status, "before": {"status": "passed"}, "after": {"status": "passed"},
            "regression": False, "message": "ok"}
    return {"project_path": "/x/demo", "status": status, "test_json": json.dumps(test)}


def test_certificate_has_hashes_and_no_code():
    diff_hash = hashlib.sha256(DIFF.encode()).hexdigest()
    store.init_audit_table()
    entry = store.add_record(AuditRecord(
        finding_id="f1", file="a.py", diff_hash=diff_hash, test_result="pass",
        decision="approved", approver="tester",
    ))
    page = build_certificate(_row(), _proposal(), _finding(), None)
    assert diff_hash in page
    assert "passed" in page
    assert entry["record_hash"] in page
    assert "SECRET_ORIGINAL_LINE" not in page
    assert "return 1 / 0" not in page


def test_certificate_without_audit_record_says_not_available():
    page = build_certificate(_row(), _proposal(), _finding(), None)
    assert "not available" in page


def test_pending_proposal_gets_409(monkeypatch):
    row = {"id": 1, "status": "pending", "proposal_json": _proposal().model_dump_json()}
    monkeypatch.setattr(main, "get_proposal", lambda _id: row)
    with pytest.raises(HTTPException) as exc:
        main.certificate(1)
    assert exc.value.status_code == 409
