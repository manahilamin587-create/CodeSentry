"""JavaScript/TypeScript scanner tests (Member 1, K1 / Scenario S34).

Expected results:
- Scanning samples/sample_js/ detects eval() (no-eval) and implied eval with OWASP A03 badges,
  while Python-only scanners skip cleanly with no errors.
- Attempting propose_fix on a .js finding refuses with FixError (Python-only fixing).
- Python-only projects raise ToolSkipped for both eslint_scanner and npm_audit_scanner.
- _parse_eslint_json and _parse_npm_audit_json parse JSON outputs into Finding objects.
"""
import json
from pathlib import Path

import pytest

from app.ai.fixer import FixError, propose_fix
from app.main import ScanRequest, scan_project
from app.models.finding import Category, Severity
from app.scanners import eslint_scanner, npm_audit_scanner
from app.scanners.base import ToolSkipped

SAMPLES = Path(__file__).resolve().parents[2] / "samples"


def test_scan_sample_js_finds_eval_with_owasp_and_refuses_autofix():  # S34
    sample_js = SAMPLES / "sample_js"
    res = scan_project(ScanRequest(project_path=str(sample_js)))

    assert res.tool_errors == {}
    assert res.tool_status["eslint"].status == "ran"
    assert res.tool_status["bandit"].status == "skipped"
    assert "express" in res.project.dependencies

    eval_finding = next(f for f in res.findings if f.rule_id == "no-eval")
    assert eval_finding.tool == "eslint"
    assert eval_finding.severity == Severity.HIGH
    assert eval_finding.owasp.startswith("A03")
    assert eval_finding.cwe == "CWE-95"

    with pytest.raises(FixError, match="Python files"):
        propose_fix(eval_finding, sample_js)


def test_python_only_project_skips_js_scanners(tmp_path):
    (tmp_path / "ok.py").write_text("x = 1\n", encoding="utf-8")

    with pytest.raises(ToolSkipped):
        eslint_scanner.scan(tmp_path)
    with pytest.raises(ToolSkipped):
        npm_audit_scanner.scan(tmp_path)


def test_parse_eslint_and_npm_audit_json(tmp_path):
    (tmp_path / "index.js").write_text("eval(x);\n", encoding="utf-8")
    eslint_json = json.dumps(
        [
            {
                "filePath": str(tmp_path / "index.js"),
                "messages": [
                    {
                        "ruleId": "no-eval",
                        "severity": 2,
                        "line": 1,
                        "message": "eval can be harmful.",
                    }
                ],
            }
        ]
    )
    eslint_findings = eslint_scanner._parse_eslint_json(eslint_json, tmp_path)
    assert len(eslint_findings) == 1
    assert eslint_findings[0].category == Category.SECURITY
    assert eslint_findings[0].severity == Severity.HIGH

    npm_json = json.dumps(
        {
            "vulnerabilities": {
                "lodash": {
                    "severity": "high",
                    "via": [{"title": "Prototype Pollution"}],
                }
            }
        }
    )
    npm_findings = npm_audit_scanner._parse_npm_audit_json(npm_json, "package-lock.json")
    assert len(npm_findings) == 1
    assert npm_findings[0].tool == "npm-audit"
    assert npm_findings[0].severity == Severity.HIGH
    assert "Prototype Pollution" in npm_findings[0].message
