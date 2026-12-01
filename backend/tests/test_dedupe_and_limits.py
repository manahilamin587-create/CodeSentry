import json

from app.ai import reviewer
from app.models.finding import Category, Finding, Severity
from app.parser.project_parser import parse_project
from app.scanners import bandit_scanner
from app.scanners.dedupe import dedupe_findings


def make_finding(tool, rule, line, severity=Severity.MEDIUM, category=Category.BUG):
    return Finding(
        id=f"{tool}-{rule}-a.py-{line}", tool=tool, category=category,
        rule_id=rule, severity=severity, file="a.py", line=line, message="m",
    )


def test_dedupe_merges_same_line_and_category():
    a = make_finding("ruff", "F821", 6)
    b = make_finding("mypy", "name-defined", 6)
    c = make_finding("ruff", "F401", 1, Severity.LOW)
    out = dedupe_findings([b, a, c])
    assert [f.line for f in out] == [1, 6]
    assert out[1].tool == "ruff"
    assert "mypy name-defined" in out[1].details


def test_dedupe_keeps_different_categories_on_one_line():
    sec = make_finding("bandit", "B307", 4, category=Category.SECURITY)
    bug = make_finding("ruff", "F821", 4)
    assert len(dedupe_findings([sec, bug])) == 2


def test_ai_review_skips_same_line_and_category(tmp_path, monkeypatch):
    (tmp_path / "app.py").write_text("def run(x):\n    return eval(x)\n")
    fake_reply = json.dumps([
        {"line": 2, "rule_id": "EVAL", "category": "security", "severity": "HIGH",
         "message": "eval on user input", "explanation": "x"},
        {"line": 1, "rule_id": "NO-CHECK", "category": "bug", "severity": "LOW",
         "message": "Missing input check", "explanation": "y"},
    ])
    monkeypatch.setattr(reviewer, "ask_llm", lambda *a, **k: fake_reply)
    known = bandit_scanner.scan(tmp_path)  # B307 on line 2, security
    found = reviewer.review_file(tmp_path, "app.py", known)
    assert [f.line for f in found] == [1]


def test_large_and_non_utf8_files_are_skipped_not_fatal(tmp_path):
    (tmp_path / "ok.py").write_text("x = 1\n")
    (tmp_path / "latin.py").write_bytes("name = 'caf\xe9'\n".encode("latin-1"))
    (tmp_path / "big.py").write_text("x = 1\n" * 200_000)
    reasons = {f.path: f.skipped for f in parse_project(tmp_path).files}
    assert reasons["ok.py"] is None
    assert "UTF-8" in reasons["latin.py"]
    assert "too large" in reasons["big.py"]