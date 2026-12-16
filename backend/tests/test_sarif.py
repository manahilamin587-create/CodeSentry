"""K7: SARIF 2.1.0 export. Expected results (S42):
version 2.1.0, driver CodeSentry; HIGH/MEDIUM/LOW -> error/warning/note; owasp and cwe
in rule properties; startLine >= 1; no raw secret anywhere; clean sample has 0 results.
"""
import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.models.finding import Category, Finding, Severity
from app.sarif import findings_to_sarif

client = TestClient(app)
SAMPLES = Path(__file__).resolve().parents[2] / "samples"
RAW = "sk_live_RAWSECRET1234567890"


def finding(sev, line=3, **over):
    data = dict(id=f"secrets-X-a.py-{line}", tool="secrets", category=Category.SECURITY,
                rule_id="X", severity=sev, file="C:\\proj\\a.py", line=line,
                message="Hardcoded key detected (sk_l****).", code_snippet=f'KEY = "{RAW}"',
                owasp="A02 Cryptographic Failures", cwe="CWE-798")
    data.update(over)
    return Finding(**data)


def test_structure_and_levels():
    doc = findings_to_sarif("C:\\proj", [finding(Severity.HIGH, 1), finding(Severity.MEDIUM, 2, rule_id="Y"),
                                          finding(Severity.LOW, 0, rule_id="Z")])
    assert doc["version"] == "2.1.0"
    assert doc["runs"][0]["tool"]["driver"]["name"] == "CodeSentry"
    assert [r["level"] for r in doc["runs"][0]["results"]] == ["error", "warning", "note"]
    for r in doc["runs"][0]["results"]:
        loc = r["locations"][0]["physicalLocation"]
        assert loc["region"]["startLine"] >= 1
        assert loc["artifactLocation"]["uri"] == "a.py"


def test_rules_are_deduplicated_and_tagged():
    doc = findings_to_sarif("C:\\proj", [finding(Severity.HIGH, 1), finding(Severity.HIGH, 2)])
    rules = doc["runs"][0]["tool"]["driver"]["rules"]
    assert len(rules) == 1
    assert rules[0]["properties"]["owasp"] == "A02 Cryptographic Failures"
    assert "CWE-798" in rules[0]["properties"]["tags"]


def test_raw_secret_never_appears():
    text = json.dumps(findings_to_sarif("C:\\proj", [finding(Severity.HIGH)]))
    assert RAW not in text


def test_endpoint_on_clean_sample_is_empty_and_a_download():
    r = client.get("/report/sarif", params={"project_path": str(SAMPLES / "sample_clean")})
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/sarif+json")
    assert "codesentry.sarif.json" in r.headers["content-disposition"]
    assert r.json()["runs"][0]["results"] == []