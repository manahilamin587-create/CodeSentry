"""Scan history and score trend tests (Member 1, G3 / Scenario S26).

Expected results:
- Recording two scans returns them in chronological order (oldest first).
- Querying an unknown project path returns an empty list.
- Limit returns the most recent N entries in chronological order.
- If record_scan raises an exception, scan_project still completes normally.
- GET /history returns the recorded entries in order.
- Scanning a project, fixing a finding, and re-scanning records an improving score/grade trend.
"""
from app import history, main


def test_records_two_scans_in_order_and_unknown_is_empty(tmp_path, monkeypatch):
    monkeypatch.setattr(history, "DB_PATH", tmp_path / "hist.db")

    history.record_scan("/tmp/proj", 42, "D", 9, scanned_at="2026-12-12T10:00:00+00:00")
    history.record_scan("/tmp/proj", 81, "B", 3, scanned_at="2026-12-12T10:05:00+00:00")

    entries = history.get_history("/tmp/proj")
    assert [(e.score, e.grade, e.findings_count) for e in entries] == [
        (42, "D", 9),
        (81, "B", 3),
    ]
    assert history.get_history("/tmp/unknown") == []


def test_limit_returns_latest_in_chronological_order(tmp_path, monkeypatch):
    monkeypatch.setattr(history, "DB_PATH", tmp_path / "hist.db")

    for i, pts in enumerate((40, 60, 75, 95), start=1):
        history.record_scan("/tmp/proj", pts, "A", 1, scanned_at=f"2026-12-12T10:0{i}:00+00:00")

    entries = history.get_history("/tmp/proj", limit=2)
    assert [e.score for e in entries] == [75, 95]


def test_record_scan_failure_does_not_break_scan(tmp_path, monkeypatch):
    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / "ok.py").write_text("def add(a: int, b: int) -> int:\n    return a + b\n", encoding="utf-8")

    def boom(*args, **kwargs):
        raise RuntimeError("disk full")

    monkeypatch.setattr(main, "record_scan", boom)

    res = main.scan_project(main.ScanRequest(project_path=str(proj)))
    assert res.security_score == 100
    assert res.grade == "A"


def test_history_endpoint_and_improving_trend_on_rescan(tmp_path, monkeypatch):  # S26
    monkeypatch.setattr(history, "DB_PATH", tmp_path / "hist.db")

    proj = tmp_path / "demo"
    proj.mkdir()
    target = proj / "app.py"
    target.write_text(
        'AWS_KEY = "AKIAIOSFODNN7EXAMPLE"\n'
        "def bad(expr):\n"
        "    return eval(expr)\n",
        encoding="utf-8",
    )

    first = main.scan_project(main.ScanRequest(project_path=str(proj)))
    assert first.security_score < 100

    # Re-scan without fix (2nd scan)
    second = main.scan_project(main.ScanRequest(project_path=str(proj)))
    assert second.security_score == first.security_score

    # Fix the issues and re-scan (3rd scan)
    target.write_text(
        "def safe(x: int) -> int:\n    return x + 1\n",
        encoding="utf-8",
    )
    third = main.scan_project(main.ScanRequest(project_path=str(proj)))
    assert third.security_score == 100
    assert third.grade == "A"

    entries = main.scan_history(project_path=str(proj))
    assert len(entries) == 3
    assert entries[-1].score > entries[0].score
    assert entries[-1].grade == "A"
