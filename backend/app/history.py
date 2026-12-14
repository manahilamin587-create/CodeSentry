import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from pydantic import BaseModel

from app import db

DB_PATH: Path | None = None


class HistoryEntry(BaseModel):
    id: int
    project_path: str
    scanned_at: str
    score: int
    grade: str
    findings_count: int


def _resolve_db_path() -> Path:
    """Resolve the history database path dynamically at call time."""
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
            CREATE TABLE IF NOT EXISTS scan_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_path TEXT NOT NULL,
                scanned_at TEXT NOT NULL,
                score INTEGER NOT NULL,
                grade TEXT NOT NULL,
                findings_count INTEGER NOT NULL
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


def init_history_table() -> None:
    """Ensure the scan_history table exists."""
    with _connect():
        pass


def record_scan(
    project_path: str,
    score: int,
    grade: str,
    findings_count: int,
    scanned_at: str | None = None,
) -> int:
    """Persist numeric scan summary and path only (never code or findings)."""
    ts = scanned_at or datetime.now(timezone.utc).isoformat(timespec="seconds")
    with _connect() as conn:
        cur = conn.execute(
            """
            INSERT INTO scan_history (project_path, scanned_at, score, grade, findings_count)
            VALUES (?, ?, ?, ?, ?)
            """,
            (project_path, ts, int(score), grade, int(findings_count)),
        )
        return int(cur.lastrowid)


def get_history(project_path: str, limit: int = 10) -> list[HistoryEntry]:
    """Return the latest scans for a project in chronological order (oldest to newest)."""
    if limit <= 0 or not project_path:
        return []
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT id, project_path, scanned_at, score, grade, findings_count
            FROM scan_history
            WHERE project_path = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (project_path, int(limit)),
        ).fetchall()
    return [HistoryEntry(**dict(r)) for r in reversed(rows)]
