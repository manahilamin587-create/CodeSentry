"""Evaluation runner tests (Member 3). Expected results:
- the answer key in samples/known_bugs.md is read (33 rows at the time of writing, at least 30)
- a run on the clean sample writes raw_scan.csv with the agreed columns and ZERO findings
- the runner refuses a folder that is not a sample and was not given with --outside
- the samples are byte-identical after a run
"""
import csv
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("run_eval", ROOT / "eval" / "run_eval.py")
run_eval = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run_eval)

AGREED = ["project", "finding", "tool", "expected", "found", "time", "test_result"]


def test_answer_key_is_read():
    key = run_eval.load_key()
    assert len(key) >= 30
    k01 = next(k for k in key if k.id == "K01")
    assert (k01.project, k01.rel_file, k01.start, k01.type) == ("sample_app1", "db.py", 3, "security")
    k15 = next(k for k in key if k.id == "K15")
    assert (k15.start, k15.end) == (1, 3)  # a line range is understood


def test_clean_sample_gives_agreed_columns_and_zero_findings(tmp_path):
    result = run_eval.main(["--samples", "sample_clean", "--runs", "1", "--out-dir", str(tmp_path)])
    with (tmp_path / "raw_scan.csv").open(encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        assert reader.fieldnames[: len(AGREED)] == AGREED
        rows = list(reader)
    assert rows == []  # sample_clean must report zero findings
    assert result["fp"] == 0 and result["fn"] == 0
    assert (tmp_path / "raw_timing.csv").exists()


def test_samples_are_unchanged_after_a_run(tmp_path):
    before = run_eval.tree_hash(run_eval.SAMPLES)
    result = run_eval.main(["--samples", "sample_clean", "--runs", "1", "--out-dir", str(tmp_path)])
    assert run_eval.tree_hash(run_eval.SAMPLES) == before
    assert result["restored"] is False


def test_refuses_a_folder_that_is_not_a_sample(tmp_path):
    with pytest.raises(run_eval.RunnerError):
        run_eval.check_allowed(ROOT / "backend", outside=[])
    with pytest.raises(run_eval.RunnerError):
        run_eval.check_allowed(tmp_path, outside=[])  # not in samples/, not --outside


def test_outside_project_must_be_outside_the_repo():
    with pytest.raises(run_eval.RunnerError):
        run_eval.check_allowed(ROOT / "backend", outside=[ROOT / "backend"])


def test_outside_project_is_accepted_when_given_explicitly(tmp_path):
    (tmp_path / "x.py").write_text("print('hi')\n", encoding="utf-8")
    assert run_eval.check_allowed(tmp_path, outside=[tmp_path]) == tmp_path.resolve()


def test_default_pick_projects_excludes_sample_inject():
    default_names = [p.name for p in run_eval.pick_projects(None, [])]
    assert "sample_inject" not in default_names
    explicit_names = [p.name for p in run_eval.pick_projects(["sample_inject"], [])]
    assert explicit_names == ["sample_inject"]


def test_pipeline_row_runs_every_step_without_an_ai_key(tmp_path, monkeypatch):
    """propose -> approve -> test -> rollback, with the AI call replaced by a fixed fix."""
    import hashlib

    from app import db, main
    from app.ai.fixer import Proposal
    from app.models.finding import Category, Finding, Severity

    monkeypatch.setattr(db, "DB_PATH", tmp_path / "eval.db")
    db.init_db()

    project = tmp_path / "proj"
    project.mkdir()
    (project / "calc.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    (project / "test_calc.py").write_text(
        "from calc import add\n\n\ndef test_add():\n    assert add(2, 3) == 5\n", encoding="utf-8"
    )

    def fake_propose(finding, root):
        text = (Path(root) / "calc.py").read_text(encoding="utf-8")
        return Proposal(
            finding_id=finding.id, file="calc.py", start_line=1, end_line=2, note="fake",
            original_block="def add(a, b):\n    return a + b",
            fixed_block="def add(a, b):\n    result = a + b\n    return result",
            diff="--- a/calc.py\n+++ b/calc.py\n",
            file_sha256=hashlib.sha256(text.encode("utf-8")).hexdigest(),
        )

    monkeypatch.setattr(main, "propose_fix", fake_propose)
    finding = Finding(id="t-1", tool="ruff", category=Category.BUG, rule_id="X",
                      severity=Severity.LOW, file="calc.py", line=2, message="m")

    row = run_eval.pipeline_row(main, project, finding, None, has_key=False)

    assert row["error"] == ""
    assert row["test_result"] == "pass" and row["status"] == "tested-pass"
    assert all(row[k] != "" for k in ("propose_s", "approve_s", "test_s", "rollback_s", "time"))
    # the original project is untouched: the fix ran on a copy
    assert (project / "calc.py").read_text(encoding="utf-8") == "def add(a, b):\n    return a + b\n"