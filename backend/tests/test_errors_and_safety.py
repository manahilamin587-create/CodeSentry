import types

import httpx
import openai
import pytest
from fastapi import HTTPException

from app import main
from app.ai import client
from app.ai.applier import ApplyError, apply_proposal, rollback_proposal
from app.ai.client import AIError, ask_llm
from app.ai.fixer import Proposal
from app.scanners import ruff_scanner

REQUEST = httpx.Request("POST", "http://example.test")


def status_error(cls, code):
    return cls("boom", response=httpx.Response(code, request=REQUEST), body=None)


class FakeClient:
    def __init__(self, exc):
        self.exc = exc
        self.calls = 0
        self.chat = types.SimpleNamespace(
            completions=types.SimpleNamespace(create=self._create)
        )

    def _create(self, **kwargs):
        self.calls += 1
        raise self.exc


@pytest.fixture
def fake(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "test-model")
    monkeypatch.setattr(client.time, "sleep", lambda s: None)

    def install(exc):
        f = FakeClient(exc)
        monkeypatch.setattr(client, "_get_client", lambda: f)
        return f

    return install


def test_rate_limit_is_retried_then_explained(fake):  # S12
    f = fake(status_error(openai.RateLimitError, 429))
    with pytest.raises(AIError, match="rate limit"):
        ask_llm("s", "u")
    assert f.calls == 3


def test_wrong_key_is_explained_without_retrying(fake):
    f = fake(status_error(openai.AuthenticationError, 401))
    with pytest.raises(AIError, match="key was rejected"):
        ask_llm("s", "u")
    assert f.calls == 1


def test_unknown_model_names_the_model(fake):
    f = fake(status_error(openai.NotFoundError, 404))
    with pytest.raises(AIError, match="test-model"):
        ask_llm("s", "u")
    assert f.calls == 1


def test_no_internet_is_retried_then_explained(fake):
    f = fake(openai.APIConnectionError(request=REQUEST))
    with pytest.raises(AIError, match="Cannot reach"):
        ask_llm("s", "u")
    assert f.calls == 3


def test_provider_outage_is_retried_then_explained(fake):
    f = fake(status_error(openai.InternalServerError, 500))
    with pytest.raises(AIError, match="status 500"):
        ask_llm("s", "u")
    assert f.calls == 3


def test_other_provider_errors_are_not_retried(fake):
    f = fake(status_error(openai.BadRequestError, 400))
    with pytest.raises(AIError, match="status 400"):
        ask_llm("s", "u")
    assert f.calls == 1


def test_missing_key_and_missing_model(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "test-model")
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    with pytest.raises(AIError, match="LLM_API_KEY"):
        ask_llm("s", "u")
    monkeypatch.delenv("LLM_MODEL", raising=False)
    with pytest.raises(AIError, match="LLM_MODEL"):
        ask_llm("s", "u")


def test_endpoint_shows_the_clear_message(tmp_path, monkeypatch):
    project = tmp_path / "project"
    project.mkdir()
    (project / "calc.py").write_text("import os\n", encoding="utf-8")
    finding = next(f for f in ruff_scanner.scan(project) if f.rule_id == "F401")

    def broken(*args, **kwargs):
        raise AIError("AI rate limit reached. Wait a minute and try again.")

    monkeypatch.setattr(main, "propose_fix", broken)
    with pytest.raises(HTTPException) as err:
        main.propose(main.ExplainRequest(project_path=str(project), finding=finding))
    assert err.value.status_code == 503
    assert "rate limit" in err.value.detail


def test_paths_outside_the_project_are_refused(tmp_path):  # S13
    project = tmp_path / "project"
    project.mkdir()
    outside = tmp_path / "outside.py"
    outside.write_text("x = 1\n", encoding="utf-8")
    proposal = Proposal(
        finding_id="x",
        file="../outside.py",
        start_line=1,
        end_line=1,
        note="",
        original_block="x = 1",
        fixed_block="x = 2",
        diff="",
        file_sha256="0" * 64,
    )
    with pytest.raises(ApplyError, match="outside"):
        apply_proposal(proposal, project)
    with pytest.raises(ApplyError, match="outside"):
        rollback_proposal(proposal, project, "x = 1\n")
    assert outside.read_text(encoding="utf-8") == "x = 1\n"