"""F9 report. Expected results:
S23: the report page shows the grade, the OWASP categories and the audit summary,
     escapes anything that looks like HTML, and holds no code or key.
"""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import report


def fake_data(**over):
    data = {
        "generated": "2026-12-12T10:00:00+00:00", "project": "C:/lab/demo", "files_scanned": 6,
        "score": 42, "grade": "D", "total": 3,
        "by_severity": {"HIGH": 1, "MEDIUM": 1, "LOW": 1},
        "by_owasp": {"A03 Injection": 2, "Not mapped": 1},
        "top": [{"severity": "HIGH", "where": "db.py:3", "tool": "bandit",
                 "owasp": "A03 Injection", "message": "SQL built from <b>input</b>"}],
        "fixes": [{"id": 1, "finding_id": "bandit-B608-db.py-3", "file": "db.py",
                   "status": "tested-pass", "decided_at": ""}],
        "audit": {"available": True, "ok": True, "status": "ok", "message": "All records match.",
                  "checked": 5, "database_count": 5, "chain_count": 5,
                  "statuses": {"ok": 5}, "bad_records": []},
    }
    data.update(over)
    return data


def test_report_shows_grade_categories_and_audit_line():
    page = report.render_report(fake_data())
    assert ">D<" in page and "42 / 100" in page
    assert "A03 Injection" in page
    assert "Audit chain: 5 records" in page and "All records verified" in page
    assert "1 tested-pass" in page


def test_report_escapes_html_and_has_no_code():
    page = report.render_report(fake_data())
    assert "<b>input</b>" not in page and "&lt;b&gt;input&lt;/b&gt;" in page


def test_report_names_a_broken_audit_record():
    audit = {"available": True, "ok": False, "status": "broken-link",
             "message": "The chain of hashes is cut: a record was removed.", "checked": 4,
             "database_count": 4, "chain_count": 5, "statuses": {"ok": 3, "broken-link": 1},
             "bad_records": [4]}
    page = report.render_report(fake_data(audit=audit))
    assert "The chain of hashes is cut" in page and "Affected records: [4]" in page


def test_report_with_no_findings_and_no_fixes():
    page = report.render_report(fake_data(total=0, by_severity={}, by_owasp={}, top=[], fixes=[], grade="A", score=100))
    assert "No findings." in page and "No fixes proposed yet." in page


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(report, "gather", lambda path, exclude_tests=False: fake_data(project=path))
    app = FastAPI()
    app.include_router(report.router)
    return TestClient(app)


def test_report_endpoint_shows_and_downloads(client):
    r = client.get("/report", params={"project_path": "C:/lab/demo"})
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]
    assert "attachment" not in r.headers.get("content-disposition", "")
    d = client.get("/report", params={"project_path": "C:/lab/demo", "download": "true"})
    assert "codesentry_security_report.html" in d.headers["content-disposition"]