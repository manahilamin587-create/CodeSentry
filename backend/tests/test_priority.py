"""Priority ranking ("Fix first") tests (Member 1, G2 / Scenario S27).

Expected results:
- Three fixed findings (HIGH security, MEDIUM bug, LOW style) return in that order with scores 40, 15, 5.
- Empty findings list returns an empty list.
- Secrets findings receive +10 bonus over non-secret security findings of the same severity.
- Ties break deterministically by file name and line number, and limit caps the output.
- Scanning samples/sample_app1 returns <= 5 fix_first items with HIGH/secrets first and non-empty why.
"""
from pathlib import Path

from app.main import ScanRequest, scan_project
from app.models.finding import Category, Finding, Severity
from app.priority import rank

SAMPLES = Path(__file__).resolve().parents[2] / "samples"


def _make(
    rule: str,
    sev: Severity,
    cat: Category,
    tool: str = "bandit",
    file: str = "a.py",
    line: int = 1,
    owasp: str = "",
) -> Finding:
    return Finding(
        id=f"{tool}-{rule}-{file}-{line}",
        tool=tool,
        category=cat,
        rule_id=rule,
        severity=sev,
        file=file,
        line=line,
        message="msg",
        owasp=owasp,
    )


def test_ranks_high_security_medium_bug_low_style_in_order():
    low_style = _make("F401", Severity.LOW, Category.BUG, tool="ruff", line=1)
    med_bug = _make("return-value", Severity.MEDIUM, Category.BUG, tool="mypy", line=5)
    high_sec = _make(
        "B605", Severity.HIGH, Category.SECURITY, tool="bandit", line=10, owasp="A03 Injection"
    )

    ranked = rank([low_style, med_bug, high_sec])

    assert [r.rule_id for r in ranked] == ["B605", "return-value", "F401"]
    assert [r.score for r in ranked] == [40, 15, 5]
    assert "High severity" in ranked[0].why
    assert "OWASP A03" in ranked[0].why


def test_empty_findings_gives_empty_result():
    assert rank([]) == []


def test_secrets_bonus_and_deterministic_tie_break():
    sec_bandit = _make("B324", Severity.HIGH, Category.SECURITY, tool="bandit", file="a.py", line=1)
    sec_secret = _make(
        "aws-access-key", Severity.HIGH, Category.SECURITY, tool="secrets", file="z.py", line=9
    )
    tie_b = _make("F821", Severity.MEDIUM, Category.BUG, tool="ruff", file="b.py", line=2)
    tie_a2 = _make("F821", Severity.MEDIUM, Category.BUG, tool="ruff", file="a.py", line=10)
    tie_a1 = _make("F821", Severity.MEDIUM, Category.BUG, tool="ruff", file="a.py", line=3)

    ranked = rank([tie_b, sec_bandit, tie_a2, sec_secret, tie_a1], limit=5)

    assert [r.finding_id for r in ranked] == [
        sec_secret.id,
        sec_bandit.id,
        tie_a1.id,
        tie_a2.id,
        tie_b.id,
    ]
    assert ranked[0].score == 50
    assert ranked[1].score == 40


def test_limit_caps_results():
    items = [_make(f"R{i}", Severity.LOW, Category.BUG, tool="ruff", line=i) for i in range(1, 10)]
    ranked = rank(items, limit=5)
    assert len(ranked) == 5


def test_scan_sample_app1_populates_fix_first():  # S27
    res = scan_project(ScanRequest(project_path=str(SAMPLES / "sample_app1")))
    assert 1 <= len(res.fix_first) <= 5
    scores = [item.score for item in res.fix_first]
    assert scores == sorted(scores, reverse=True)
    assert all(item.why for item in res.fix_first)
    assert res.fix_first[0].severity == Severity.HIGH
