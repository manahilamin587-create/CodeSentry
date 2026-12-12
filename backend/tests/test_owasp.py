"""OWASP and CWE mapping tests (Member 1, F2).

Expected results:
- SQL injection (B608) maps to A03 Injection and CWE-89.
- Command injection (B602, B605), weak crypto (B324), insecure deserialization (B301),
  hardcoded secrets (B105, secrets scanner), and vulnerable dependencies (pip-audit) map to
  their expected OWASP Top 10 category and CWE.
- Unknown rules map to ('', '') without crashing.
- Every security rule in eval/raw_scan.csv maps to a non-empty OWASP category.
"""
import csv
from pathlib import Path

from app.models.finding import Category, Finding, Severity
from app.scanners.owasp import apply_owasp, lookup_owasp

RAW_SCAN = Path(__file__).resolve().parents[2] / "eval" / "raw_scan.csv"


def _make_finding(rule_id: str, tool: str = "bandit", category: Category = Category.SECURITY) -> Finding:
    return Finding(
        id=f"{tool}-{rule_id}-app.py-1",
        tool=tool,
        category=category,
        rule_id=rule_id,
        severity=Severity.HIGH,
        file="app.py",
        line=1,
        message="issue",
    )


def test_sql_injection_gets_a03_and_cwe89():
    owasp, cwe = lookup_owasp("B608", "bandit")
    assert owasp.startswith("A03")
    assert cwe == "CWE-89"


def test_unknown_rule_returns_empty_strings():
    owasp, cwe = lookup_owasp("UNKNOWN-RULE-999", "ruff")
    assert owasp == ""
    assert cwe == ""

    out = apply_owasp([_make_finding("UNKNOWN-RULE-999", tool="ruff", category=Category.BUG)])
    assert out[0].owasp == ""
    assert out[0].cwe == ""


def test_core_rules_and_tools_map_correctly():
    assert lookup_owasp("B602", "bandit") == ("A03 Injection", "CWE-78")
    assert lookup_owasp("B605", "bandit") == ("A03 Injection", "CWE-78")
    assert lookup_owasp("B324", "bandit") == ("A02 Cryptographic Failures", "CWE-327")
    assert lookup_owasp("B301", "bandit") == ("A08 Software and Data Integrity Failures", "CWE-502")
    assert lookup_owasp("B105", "bandit") == ("A07 Identification and Authentication Failures", "CWE-798")
    assert lookup_owasp("aws-access-key", "secrets")[0].startswith("A07")
    assert lookup_owasp("PYSEC-2099-1", "pip-audit")[0].startswith("A06")


def test_every_security_rule_in_raw_scan_is_covered():
    with RAW_SCAN.open(newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    sec_rules = {(r["rule_id"], r["tool"]) for r in rows if r["category"] == "security" and r["rule_id"]}
    assert sec_rules
    for rule_id, tool in sec_rules:
        owasp, cwe = lookup_owasp(rule_id, tool)
        assert owasp, f"Missing OWASP mapping for {tool} {rule_id}"
        assert cwe, f"Missing CWE mapping for {tool} {rule_id}"
