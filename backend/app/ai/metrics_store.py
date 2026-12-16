"""K5: SQLite-backed AI model benchmark and token/latency telemetry store.

Records counts, timings, model names, tasks, and outcomes only — never source
code, prompts, or responses. Resolves the database path dynamically at call
time (matching ``app.history``) so tests can point to ``tmp_path``.
"""
from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel

from app import db

DB_PATH: Path | None = None

VALID_TASKS = frozenset({"explain", "review", "propose-fix"})
VALID_OUTCOMES = frozenset(
    {
        "ok",
        "blocked-guardrail",
        "redacted-refused",
        "error",
        "tested-pass",
        "tested-fail",
    }
)


class ModelMetrics(BaseModel):
    model: str
    calls: int
    avg_latency_s: float
    total_tokens: int
    proposals: int
    guardrails_blocked: int
    tests_passed: int


def _resolve_db_path() -> Path:
    """Resolve the metrics database path dynamically at call time."""
    if DB_PATH is not None:
        return Path(DB_PATH)
    env_path = os.environ.get("CODESENTRY_DB_PATH")
    if env_path:
        return Path(env_path)
    return Path(db.DB_PATH)


@contextmanager
def _connect():
    path = _resolve_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10.0)
    conn.row_factory = sqlite3.Row
    try:
        try:
            conn.execute("PRAGMA journal_mode=WAL")
        except sqlite3.OperationalError:
            pass
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS ai_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                task TEXT NOT NULL,
                model TEXT NOT NULL,
                latency_ms REAL NOT NULL DEFAULT 0,
                prompt_tokens INTEGER NOT NULL DEFAULT 0,
                completion_tokens INTEGER NOT NULL DEFAULT 0,
                total_tokens INTEGER NOT NULL DEFAULT 0,
                outcome TEXT NOT NULL
            )
            """
        )
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_metrics_table() -> None:
    """Ensure the ai_runs table exists."""
    with _connect():
        pass


def record_ai_run(
    task: str,
    model: str,
    latency_ms: float = 0.0,
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    total_tokens: int = 0,
    outcome: str = "ok",
    created_at: str | None = None,
) -> int:
    """Persist numeric AI call telemetry only (never code, prompts, or replies)."""
    ts = created_at or datetime.now(UTC).isoformat(timespec="seconds")
    clean_model = (model or "unknown").strip() or "unknown"
    clean_task = (task or "unknown").strip() or "unknown"
    clean_outcome = (outcome or "ok").strip() or "ok"
    p_tok = max(0, int(prompt_tokens or 0))
    c_tok = max(0, int(completion_tokens or 0))
    t_tok = max(0, int(total_tokens or (p_tok + c_tok)))
    lat = max(0.0, round(float(latency_ms or 0.0), 2))

    with _connect() as conn:
        cur = conn.execute(
            """
            INSERT INTO ai_runs (
                created_at, task, model, latency_ms,
                prompt_tokens, completion_tokens, total_tokens, outcome
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (ts, clean_task, clean_model, lat, p_tok, c_tok, t_tok, clean_outcome),
        )
        return int(cur.lastrowid)


def get_model_metrics() -> list[ModelMetrics]:
    """Aggregate live AI telemetry per model for GET /ai/metrics (H8)."""
    is_call_expr = (
        "(outcome IN ('ok', 'error') "
        "OR (outcome IN ('blocked-guardrail', 'redacted-refused') "
        "AND (latency_ms > 0 OR total_tokens > 0)))"
    )
    query = f"""
        SELECT
            model,
            SUM(CASE WHEN {is_call_expr} THEN 1 ELSE 0 END) AS calls,
            AVG(CASE WHEN {is_call_expr} THEN latency_ms END) AS avg_latency_ms,
            COALESCE(SUM(total_tokens), 0) AS total_tokens,
            SUM(CASE WHEN task = 'propose-fix' AND {is_call_expr} THEN 1 ELSE 0 END) AS proposals,
            SUM(CASE WHEN outcome = 'blocked-guardrail' THEN 1 ELSE 0 END) AS guardrails_blocked,
            SUM(CASE WHEN outcome = 'tested-pass' THEN 1 ELSE 0 END) AS tests_passed
        FROM ai_runs
        GROUP BY model
        ORDER BY calls DESC, model ASC
    """
    with _connect() as conn:
        rows = conn.execute(query).fetchall()

    results: list[ModelMetrics] = []
    for row in rows:
        avg_ms = row["avg_latency_ms"]
        avg_s = round(float(avg_ms) / 1000.0, 2) if avg_ms is not None else 0.0
        results.append(
            ModelMetrics(
                model=row["model"],
                calls=int(row["calls"] or 0),
                avg_latency_s=avg_s,
                total_tokens=int(row["total_tokens"] or 0),
                proposals=int(row["proposals"] or 0),
                guardrails_blocked=int(row["guardrails_blocked"] or 0),
                tests_passed=int(row["tests_passed"] or 0),
            )
        )
    return results
