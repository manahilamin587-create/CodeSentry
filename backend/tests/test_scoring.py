"""Security score and sample scan integration tests (Member 1, F3 / Scenario S19).

Expected results:
- Empty findings -> (100, 'A').
- One HIGH finding -> (90, 'A').
- Many findings -> score floors at 0 and grade 'F'.
- Boundary scores map to A (>=90), B (75-89), C (60-74), D (40-59), F (<40).
- Scanning samples/sample_app1 returns OWASP/CWE badges on mapped security findings and a valid security_score and grade.
"""
from pathlib import Path

from app.main import ScanRequest, scan_project
from app.models.finding import Category, Finding, Severity
from app.scoring import grade_for, score

SAMPLES = Path(__file__).resolve().parents[2] / "samples"


def _f(sev: Severity, idx: int = 1) -> Finding:
    return Finding(
        id=f"test-{idx}",
        tool="bandit",
        category=Category.SECURITY,
        rule_id="B105",
        severity=sev,
        file="app.py",
        line=idx,
        message="issue",
    )


def test_no_findings_gives_100_and_a():
    assert score([]) == (100, "A")


def test_one_high_gives_90_and_a():
    assert score([_f(Severity.HIGH)]) == (90, "A")


def test_many_findings_never_go_below_zero():
    findings = [_f(Severity.HIGH, i) for i in range(15)]
    assert score(findings) == (0, "F")


def test_grade_boundaries():
    assert grade_for(90) == "A"
    assert grade_for(89) == "B"
    assert grade_for(75) == "B"
    assert grade_for(74) == "C"
    assert grade_for(60) == "C"
    assert grade_for(59) == "D"
    assert grade_for(40) == "D"
    assert grade_for(39) == "F"


def test_mixed_severities():
    # 100 - (2*10 + 3*5 + 4*1) = 100 - 39 = 61 -> C
    findings = (
        [_f(Severity.HIGH, 1), _f(Severity.HIGH, 2)]
        + [_f(Severity.MEDIUM, i) for i in range(3, 6)]
        + [_f(Severity.LOW, i) for i in range(6, 10)]
    )
    assert score(findings) == (61, "C")


def test_scan_sample_app1_populates_owasp_and_score():  # S19
    res = scan_project(ScanRequest(project_path=str(SAMPLES / "sample_app1")))
    sec = [f for f in res.findings if f.category == Category.SECURITY]
    assert sec
    assert all(f.owasp for f in sec)
    assert any(f.tool == "secrets" for f in sec)
    assert 0 <= res.security_score <= 100
    assert res.grade in {"A", "B", "C", "D", "F"}
