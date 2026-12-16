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