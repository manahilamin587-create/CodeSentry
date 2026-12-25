"""K6: GitHub URL scanning. Expected results:
S41: unsafe URLs are refused with 400 and no git process starts.
S40: a valid URL is cloned with --depth 1, after "--", with GIT_TERMINAL_PROMPT=0;
     /scan-repo returns findings and commit_sha; the temp folder is deleted,
     even when the scan itself crashes.
"""
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import main as app_main
from app import repo_loader
from app.main import app

client = TestClient(app, raise_server_exceptions=False)

BAD = [
    "file:///etc/passwd",
    "http://github.com/a/b",
    "https://evil.com/a/b",
    "https://github.com/a/b; rm -rf /",
    "https://github.com/a/b --upload-pack=x",
    "https://github.com/-evil/repo",
    "https://github.com/a/../b",
    "ssh://github.com/a/b",
    "",
]


@pytest.mark.parametrize("url", BAD)
def test_unsafe_urls_are_refused_without_running_git(url, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("git must not start for an unsafe URL")

    monkeypatch.setattr(repo_loader.subprocess, "run", boom)
    assert repo_loader.is_github_url(url) is False
    r = client.post("/scan-repo", json={"repo_url": url})
    assert r.status_code == 400


def test_good_urls_are_accepted():
    assert repo_loader.is_github_url("https://github.com/pallets/itsdangerous")
    assert repo_loader.parse_github_url("https://github.com/pallets/itsdangerous.git/") == \
        "https://github.com/pallets/itsdangerous"


class FakeGit:
    def __init__(self, fail=None):
        self.calls, self.dest, self.fail = [], None, fail

    def __call__(self, args, **kw):
        self.calls.append((args, kw))
        if "clone" in args:
            if self.fail == "timeout":
                raise subprocess.TimeoutExpired(args, 60)
            if self.fail == "error":
                raise subprocess.CalledProcessError(128, args)
            self.dest = Path(args[-1])
            (self.dest / "app.py").write_text("x = 1\n", encoding="utf-8")
            return subprocess.CompletedProcess(args, 0, "", "")
        return subprocess.CompletedProcess(args, 0, "abc1234\n", "")


def quiet_scan(monkeypatch):
    monkeypatch.setattr(app_main, "SCANNERS", {})
    monkeypatch.setattr(app_main, "record_scan", lambda *a, **k: None)


def test_clone_is_shallow_safe_and_result_has_commit_sha(monkeypatch):
    git = FakeGit()
    monkeypatch.setattr(repo_loader.subprocess, "run", git)
    quiet_scan(monkeypatch)
    r = client.post("/scan-repo", json={"repo_url": "https://github.com/pallets/itsdangerous"})
    assert r.status_code == 200
    body = r.json()
    assert body["commit_sha"] == "abc1234"
    assert body["repo_url"] == "https://github.com/pallets/itsdangerous"
    assert "findings" in body
    args, kw = git.calls[0]
    assert "--depth" in args and "1" in args
    assert args[args.index("--") + 1] == "https://github.com/pallets/itsdangerous"
    assert kw["env"]["GIT_TERMINAL_PROMPT"] == "0"
    assert kw["timeout"] == 60
    assert not git.dest.exists()  # temp folder removed


def test_temp_folder_is_deleted_even_if_the_scan_crashes(monkeypatch):
    git = FakeGit()
    monkeypatch.setattr(repo_loader.subprocess, "run", git)

    def crash(req):
        raise RuntimeError("scan crashed")

    monkeypatch.setattr(app_main, "scan_project", crash)
    r = client.post("/scan-repo", json={"repo_url": "https://github.com/a/b"})
    assert r.status_code == 500
    assert git.dest is not None and not git.dest.exists()


@pytest.mark.parametrize("fail,code", [("timeout", 504), ("error", 422)])
def test_clone_failures_map_to_http_codes(fail, code, monkeypatch):
    monkeypatch.setattr(repo_loader.subprocess, "run", FakeGit(fail=fail))
    r = client.post("/scan-repo", json={"repo_url": "https://github.com/a/b"})
    assert r.status_code == code


def test_cleanup_refuses_folders_it_did_not_create(tmp_path):
    keep = tmp_path / "important"
    keep.mkdir()
    repo_loader.cleanup_temp_repo(keep)
    assert keep.exists()


def _make_remote_finding(file_name: str = "app.py", line: int = 2) -> dict:
    return {
        "id": "bandit-B605-app.py-2",
        "tool": "bandit",
        "category": "security",
        "rule_id": "B605",
        "severity": "HIGH",
        "file": file_name,
        "line": line,
        "message": "Starting a process with a shell.",
        "code_snippet": "os.system(cmd)",
    }


def _scan_with_finding(monkeypatch, source: str):
    from app.models.finding import Finding
    from app.repo_snapshot import snapshot_store

    snapshot_store.clear()
    finding = Finding(**_make_remote_finding())

    class FindingFakeGit(FakeGit):
        def __call__(self, args, **kw):
            res = super().__call__(args, **kw)
            if "clone" in args and self.dest is not None:
                (self.dest / "app.py").write_text(source, encoding="utf-8")
            return res

    git = FindingFakeGit()
    monkeypatch.setattr(repo_loader.subprocess, "run", git)
    monkeypatch.setattr(
        app_main,
        "SCANNERS",
        {"fake": lambda root: [finding]},
    )
    monkeypatch.setattr(app_main, "record_scan", lambda *a, **k: None)
    r = client.post("/scan-repo", json={"repo_url": "https://github.com/pallets/itsdangerous"})
    assert r.status_code == 200
    body = r.json()
    assert not git.dest.exists()
    assert body["remote_scan_id"]
    assert len(body["findings"]) == 1
    return body, finding.model_dump(mode="json")


def test_remote_explain_and_propose_fix_preview_after_cleanup(monkeypatch, tmp_path):
    from app import db
    from app.ai import explainer, fixer

    monkeypatch.setattr(db, "DB_PATH", tmp_path / "preview_test.db")
    source = "import os\ndef run(cmd):\n    os.system(cmd)\n"
    body, finding_payload = _scan_with_finding(monkeypatch, source)
    scan_id = body["remote_scan_id"]

    monkeypatch.setattr(
        explainer,
        "ask_llm",
        lambda *a, **k: (
            '{"what": "Shell injection risk", "why": "Untrusted input can execute commands.", '
            '"likely_false_positive": "low", "reasoning": "os.system runs through a shell."}'
        ),
    )
    exp = client.post(
        "/scan-repo/explain",
        json={"remote_scan_id": scan_id, "finding": finding_payload},
    )
    assert exp.status_code == 200
    assert exp.json()["what"] == "Shell injection risk"

    monkeypatch.setattr(
        fixer,
        "ask_llm",
        lambda *a, **k: (
            "NOTE: Use subprocess.run with shell=False.\n"
            "```python\n"
            "def run(cmd):\n"
            "    import subprocess\n"
            "    subprocess.run([cmd], shell=False, check=True)\n"
            "```\n"
        ),
    )
    prop = client.post(
        "/scan-repo/propose-fix",
        json={"remote_scan_id": scan_id, "finding": finding_payload},
    )
    assert prop.status_code == 200
    data = prop.json()
    assert data["preview_only"] is True
    assert data["id"] is None
    assert data["status"] == "preview"
    assert data["repo_url"] == "https://github.com/pallets/itsdangerous"
    assert data["commit_sha"] == "abc1234"
    assert "-    os.system(cmd)" in data["proposal"]["diff"]
    assert not (tmp_path / "preview_test.db").exists()  # nothing saved to SQLite proposals


def test_remote_propose_fix_guardrail_blocks_unsafe_fix(monkeypatch):
    from app.ai import fixer

    source = "def greet(name):\n    print(name)\n"
    body, finding_payload = _scan_with_finding(monkeypatch, source)
    scan_id = body["remote_scan_id"]

    monkeypatch.setattr(
        fixer,
        "ask_llm",
        lambda *a, **k: (
            "NOTE: Use eval.\n"
            "```python\n"
            "def greet(name):\n"
            "    eval(name)\n"
            "```\n"
        ),
    )
    prop = client.post(
        "/scan-repo/propose-fix",
        json={"remote_scan_id": scan_id, "finding": finding_payload},
    )
    assert prop.status_code == 422
    assert prop.json()["detail"].startswith("Blocked:")


def test_remote_preview_expired_and_path_traversal(monkeypatch):
    source = "import os\ndef run(cmd):\n    os.system(cmd)\n"
    body, finding_payload = _scan_with_finding(monkeypatch, source)
    scan_id = body["remote_scan_id"]

    expired = client.post(
        "/scan-repo/explain",
        json={"remote_scan_id": "does-not-exist", "finding": finding_payload},
    )
    assert expired.status_code == 410

    traversal = dict(finding_payload, file="../etc/passwd")
    missing = client.post(
        "/scan-repo/explain",
        json={"remote_scan_id": scan_id, "finding": traversal},
    )
    assert missing.status_code == 404