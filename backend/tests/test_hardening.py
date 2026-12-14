"""Senior engineering hardening tests (demo-mode guard, atomic writes, parallel scanners).

Expected results:
- /audit/demo/* endpoints succeed when CODESENTRY_DEMO_MODE is unset (default true)
  and return HTTP 403 when CODESENTRY_DEMO_MODE=false.
- apply_proposal and rollback_proposal update and restore files atomically without
  leaving temporary files in the target directory.
- scan_project runs SCANNERS concurrently and preserves every scanner key in tool_status.
"""
import hashlib

import pytest
from fastapi import HTTPException

from app import main
from app.ai.applier import apply_proposal, rollback_proposal
from app.ai.fixer import Proposal
from app.audit.router import demo_chain, demo_delete, demo_forge, demo_tamper


def test_demo_endpoints_respect_codesentry_demo_mode(monkeypatch):
    monkeypatch.delenv("CODESENTRY_DEMO_MODE", raising=False)
    res = demo_chain("on")
    assert res["chain_enabled"] is True

    monkeypatch.setenv("CODESENTRY_DEMO_MODE", "false")
    for fn, arg in (
        (demo_tamper, 1),
        (demo_delete, 1),
        (demo_forge, 1),
        (demo_chain, "off"),
    ):
        with pytest.raises(HTTPException) as exc:
            fn(arg)
        assert exc.value.status_code == 403


def test_atomic_apply_and_rollback_leave_no_temp_files(tmp_path):
    proj = tmp_path / "proj"
    proj.mkdir()
    target = proj / "calc.py"
    original = "def add(a, b):\n    return a + b\n"
    target.write_text(original, encoding="utf-8")

    proposal = Proposal(
        finding_id="f-1",
        file="calc.py",
        start_line=1,
        end_line=2,
        note="add docstring",
        original_block="def add(a, b):\n    return a + b",
        fixed_block='def add(a, b):\n    """Sum."""\n    return a + b',
        diff="--- a/calc.py\n+++ b/calc.py\n",
        file_sha256=hashlib.sha256(original.encode("utf-8")).hexdigest(),
    )

    saved = apply_proposal(proposal, proj)
    assert saved == original
    assert '"""Sum."""' in target.read_text(encoding="utf-8")
    assert [p.name for p in proj.iterdir()] == ["calc.py"]

    rollback_proposal(proposal, proj, saved)
    assert target.read_text(encoding="utf-8") == original
    assert [p.name for p in proj.iterdir()] == ["calc.py"]


def test_scan_project_runs_scanners_concurrently_and_preserves_order(tmp_path, monkeypatch):
    (tmp_path / "app.py").write_text("x = 1\n", encoding="utf-8")

    fake_scanners = {
        "bandit": lambda root: [],
        "ruff": lambda root: [],
        "mypy": lambda root: [],
        "pip-audit": lambda root: (_ for _ in ()).throw(main.ToolSkipped("no requirements")),
        "secrets": lambda root: [],
    }
    monkeypatch.setattr(main, "SCANNERS", fake_scanners)
    monkeypatch.setattr(main, "record_scan", lambda *a, **k: 1)

    res = main.scan_project(main.ScanRequest(project_path=str(tmp_path)))
    assert list(res.tool_status.keys()) == list(fake_scanners.keys())
    assert res.tool_status["pip-audit"].status == "skipped"
    assert res.security_score == 100
    assert res.grade == "A"
