"""K5 / H8: Model benchmark & token/latency tracker tests.

Expected behaviour:
- ``ask_llm`` measures elapsed latency, reads ``response.usage`` token counts
  (defaulting to 0 when omitted), and logs each run to SQLite ``ai_runs``
  without storing any code or prompts.
- ``GET /ai/metrics`` aggregates calls, avg_latency_s, total_tokens, proposals,
  guardrails_blocked, and tests_passed per model using the H8 response shape.
- Guardrail blocks and redacted refusals in ``propose_fix`` as well as
  ``tested-pass`` / ``tested-fail`` outcomes in ``test_proposal`` are logged
  without distorting ``calls`` or ``avg_latency_s``.
- Any database error inside ``metrics_store`` is swallowed so ``ask_llm`` still
  succeeds normally.
"""
import hashlib
import sqlite3
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app import db, main
from app.ai import client, fixer, metrics_store
from app.ai.fixer import Proposal
from app.models.finding import Category, Finding, Severity


def _fake_openai_response(content: str, prompt_tokens=None, completion_tokens=None, total_tokens=None):
    usage = (
        None
        if prompt_tokens is None and completion_tokens is None and total_tokens is None
        else SimpleNamespace(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
        )
    )
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))],
        usage=usage,
    )


def _fake_client(response):
    return SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(create=lambda **kwargs: response)
        )
    )


def test_ask_llm_records_latency_tokens_and_never_stores_prompts(tmp_path, monkeypatch):
    db_file = tmp_path / "metrics.db"
    monkeypatch.setattr(metrics_store, "DB_PATH", db_file)
    monkeypatch.setenv("LLM_MODEL", "openai/gpt-oss-120b")
    resp = _fake_openai_response(
        "secret-reply-body", prompt_tokens=120, completion_tokens=45, total_tokens=165
    )
    monkeypatch.setattr(client, "_get_client", lambda: _fake_client(resp))

    result = client.ask_llm("TOP_SECRET_SYSTEM_PROMPT", "TOP_SECRET_USER_CODE", task="explain")
    assert result == "secret-reply-body"

    conn = sqlite3.connect(db_file)
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT * FROM ai_runs").fetchall()
    conn.close()

    assert len(rows) == 1
    row = dict(rows[0])
    assert row["task"] == "explain"
    assert row["model"] == "openai/gpt-oss-120b"
    assert row["latency_ms"] >= 0.0
    assert row["prompt_tokens"] == 120
    assert row["completion_tokens"] == 45
    assert row["total_tokens"] == 165
    assert row["outcome"] == "ok"

    # Privacy check: neither prompt nor reply text is stored anywhere in the DB.
    raw_bytes = db_file.read_bytes()
    assert b"TOP_SECRET_SYSTEM_PROMPT" not in raw_bytes
    assert b"TOP_SECRET_USER_CODE" not in raw_bytes
    assert b"secret-reply-body" not in raw_bytes


def test_ask_llm_defaults_tokens_to_zero_when_provider_omits_usage(tmp_path, monkeypatch):
    monkeypatch.setattr(metrics_store, "DB_PATH", tmp_path / "no_usage.db")
    monkeypatch.setenv("LLM_MODEL", "qwen/qwen3.8-27b")
    resp = _fake_openai_response("ok", prompt_tokens=None)
    monkeypatch.setattr(client, "_get_client", lambda: _fake_client(resp))

    assert client.ask_llm("sys", "usr", task="review") == "ok"

    rows = metrics_store.get_model_metrics()
    assert len(rows) == 1
    assert rows[0].model == "qwen/qwen3.8-27b"
    assert rows[0].calls == 1
    assert rows[0].total_tokens == 0
    assert rows[0].proposals == 0


def test_metrics_endpoint_aggregates_per_model_accurately(tmp_path, monkeypatch):
    monkeypatch.setattr(metrics_store, "DB_PATH", tmp_path / "agg.db")

    # Model A: 2 propose-fix calls + 1 explain call, 1 guardrail block, 1 test pass
    metrics_store.record_ai_run("propose-fix", "openai/gpt-oss-120b", 1200.0, 200, 100, 300, "ok")
    metrics_store.record_ai_run("propose-fix", "openai/gpt-oss-120b", 1800.0, 250, 150, 400, "ok")
    metrics_store.record_ai_run("explain", "openai/gpt-oss-120b", 600.0, 100, 50, 150, "ok")
    # Post-call outcome events (must NOT inflate calls or dilute avg_latency_s)
    metrics_store.record_ai_run("propose-fix", "openai/gpt-oss-120b", 0.0, 0, 0, 0, "blocked-guardrail")
    metrics_store.record_ai_run("propose-fix", "openai/gpt-oss-120b", 0.0, 0, 0, 0, "tested-pass")

    # Model B: 1 propose-fix call that fails tests
    metrics_store.record_ai_run("propose-fix", "qwen/qwen3.8-27b", 2500.0, 300, 200, 500, "ok")
    metrics_store.record_ai_run("propose-fix", "qwen/qwen3.8-27b", 0.0, 0, 0, 0, "tested-fail")

    api = TestClient(main.app)
    res = api.get("/ai/metrics")
    assert res.status_code == 200
    data = res.json()

    assert data == [
        {
            "model": "openai/gpt-oss-120b",
            "calls": 3,
            "avg_latency_s": 1.2,
            "total_tokens": 850,
            "proposals": 2,
            "guardrails_blocked": 1,
            "tests_passed": 1,
        },
        {
            "model": "qwen/qwen3.8-27b",
            "calls": 1,
            "avg_latency_s": 2.5,
            "total_tokens": 500,
            "proposals": 1,
            "guardrails_blocked": 0,
            "tests_passed": 0,
        },
    ]


def test_db_failure_in_metrics_store_never_breaks_ask_llm(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "openai/gpt-oss-120b")
    resp = _fake_openai_response("still works", prompt_tokens=10, completion_tokens=5, total_tokens=15)
    monkeypatch.setattr(client, "_get_client", lambda: _fake_client(resp))

    def boom(*args, **kwargs):
        raise RuntimeError("sqlite disk full")

    monkeypatch.setattr(metrics_store, "record_ai_run", boom)

    assert client.ask_llm("sys", "usr", task="explain") == "still works"


def test_fixer_guardrail_block_and_test_proposal_outcomes_are_logged(tmp_path, monkeypatch):
    # Point db.DB_PATH to tmp_path and keep metrics_store.DB_PATH=None to verify dynamic resolution.
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "shared.db")
    monkeypatch.setattr(metrics_store, "DB_PATH", None)
    db.init_db()
    monkeypatch.setenv("LLM_MODEL", "openai/gpt-oss-120b")

    project = tmp_path / "proj"
    project.mkdir()
    src = "def add(a, b):\n    return a + b\n"
    (project / "calc.py").write_text(src, encoding="utf-8")
    (project / "test_calc.py").write_text(
        "from calc import add\n\n\ndef test_add():\n    assert add(2, 3) == 5\n",
        encoding="utf-8",
    )

    # 1. Blocked fix via propose_fix logs blocked-guardrail
    bad_reply = (
        "NOTE: Added eval.\n"
        "```python\n"
        "def add(a, b):\n"
        "    return eval('a + b')\n"
        "```"
    )
    resp = _fake_openai_response(bad_reply, prompt_tokens=50, completion_tokens=30, total_tokens=80)
    monkeypatch.setattr(client, "_get_client", lambda: _fake_client(resp))

    finding = Finding(
        id="f-1",
        tool="ruff",
        category=Category.BUG,
        rule_id="X",
        severity=Severity.LOW,
        file="calc.py",
        line=2,
        message="demo",
    )
    with pytest.raises(fixer.FixError, match="Blocked:"):
        fixer.propose_fix(finding, project)

    # 2. Approved proposal tested via main.test_proposal logs tested-pass
    proposal = Proposal(
        finding_id="f-1",
        file="calc.py",
        start_line=1,
        end_line=2,
        note="safe",
        original_block="def add(a, b):\n    return a + b",
        fixed_block="def add(a, b):\n    total = a + b\n    return total",
        diff="",
        file_sha256=hashlib.sha256(src.encode("utf-8")).hexdigest(),
        model="openai/gpt-oss-120b",
    )
    pid = db.save_proposal(str(project), finding.model_dump_json(), proposal.model_dump_json())
    main.approve(pid)
    report = main.test_proposal(pid)
    assert report.status == "tested-pass"

    stats = metrics_store.get_model_metrics()
    assert len(stats) == 1
    assert stats[0].model == "openai/gpt-oss-120b"
    assert stats[0].calls == 1
    assert stats[0].proposals == 1
    assert stats[0].total_tokens == 80
    assert stats[0].guardrails_blocked == 1
    assert stats[0].tests_passed == 1
