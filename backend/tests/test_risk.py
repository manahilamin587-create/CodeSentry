from app.ai.risk import assess
from app.models.finding import Category, Finding, Severity


def _finding(sev):
    return Finding(
        id="r1", tool="ruff", category=Category.BUG, rule_id="X", severity=sev,
        file="a.py", line=1, message="m", code_snippet="x",
    )


SMALL_A = "def f():\n    return 1\n"
SMALL_B = "def f():\n    return 2\n"


def test_small_low_fix_with_tests_is_low(tmp_path):
    (tmp_path / "test_a.py").write_text("def test_a():\n    pass\n")
    level, reasons = assess(_finding(Severity.LOW), SMALL_A, SMALL_B, tmp_path)
    assert level == "Low"
    assert reasons


def test_high_severity_big_change_no_tests_is_high(tmp_path):
    big = "def f():\n" + "".join(f"    y{i} = {i}\n" for i in range(25)) + "    return 1\n"
    level, reasons = assess(_finding(Severity.HIGH), SMALL_A, big, tmp_path)
    assert level == "High"
    assert any("no tests" in r for r in reasons)


def test_boundary_medium(tmp_path):
    level, _ = assess(_finding(Severity.MEDIUM), SMALL_A, SMALL_B, tmp_path)  # 1 + 2 = 3
    assert level == "Medium"
