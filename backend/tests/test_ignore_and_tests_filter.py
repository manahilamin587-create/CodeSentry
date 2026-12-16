"""Tests for exclude_tests (H7) and .codesentryignore filtering (K3 / Scenario S35).

Expected results:
- Default scan includes findings from both app.py and tests/test_app.py.
- Scan with exclude_tests=True removes findings and files under tests/, test_*, *_test.py,
  and conftest.py, updating tool_status counts and security score.
- .codesentryignore patterns exclude matching files and folders even when exclude_tests=False.
- GET /report and GET /report/sarif accept exclude_tests=True.
"""
import json

from app.main import ScanRequest, scan_project
from app.report import sarif_report, security_report


def test_exclude_tests_and_codesentryignore(tmp_path):  # S35
    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / "app.py").write_text("def run(x):\n    return eval(x)\n", encoding="utf-8")
    tests_dir = proj / "tests"
    tests_dir.mkdir()
    (tests_dir / "test_app.py").write_text(
        'API_KEY = "AKIAIOSFODNN7EXAMPLE"\n'
        "def test_ok():\n"
        "    assert True\n",
        encoding="utf-8",
    )
    ignored_dir = proj / "generated"
    ignored_dir.mkdir()
    (ignored_dir / "vendor.py").write_text(
        'SECRET_TOKEN = "sk-vendor-9988776655"\n',
        encoding="utf-8",
    )
    (proj / ".codesentryignore").write_text("# comment\ngenerated/\n", encoding="utf-8")

    with_tests = scan_project(ScanRequest(project_path=str(proj), exclude_tests=False))
    with_tests_files = {f.file for f in with_tests.findings}
    assert "app.py" in with_tests_files
    assert "tests/test_app.py" in with_tests_files
    assert "generated/vendor.py" not in with_tests_files

    no_tests = scan_project(ScanRequest(project_path=str(proj), exclude_tests=True))
    no_tests_files = {f.file for f in no_tests.findings}
    assert "app.py" in no_tests_files
    assert "tests/test_app.py" not in no_tests_files
    assert "generated/vendor.py" not in no_tests_files
    assert no_tests.files_scanned < with_tests.files_scanned
    assert no_tests.security_score > with_tests.security_score


def test_reports_accept_exclude_tests(tmp_path):
    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / "app.py").write_text("def ok() -> int:\n    return 1\n", encoding="utf-8")
    tests_dir = proj / "tests"
    tests_dir.mkdir()
    (tests_dir / "test_ok.py").write_text(
        'AWS = "AKIAIOSFODNN7EXAMPLE"\n',
        encoding="utf-8",
    )

    html_resp = security_report(project_path=str(proj), exclude_tests=True)
    assert "100 / 100" in html_resp.body.decode("utf-8")

    sarif_resp = sarif_report(project_path=str(proj), exclude_tests=True)
    doc = json.loads(sarif_resp.body.decode("utf-8"))
    assert doc["runs"][0]["results"] == []
