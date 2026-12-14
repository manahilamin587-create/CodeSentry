import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from app.audit import signing
from app.audit.hashing import hash_record, hashable
from app.audit.record import AuditRecord

# backend/codesentry.db (same file as db.py, separate table)
DB_PATH = Path(__file__).resolve().parents[2] / "codesentry.db"
GENESIS_HASH = "0" * 64  # prev_hash of the first linked record


@contextmanager
def _db():
    conn = sqlite3.connect(DB_PATH, timeout=10.0)
    conn.row_factory = sqlite3.Row
    try:
        try:
            conn.execute("PRAGMA journal_mode=WAL")
        except sqlite3.OperationalError:
            pass
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def init_audit_table() -> None:
    with _db() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS audit_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                record_json TEXT NOT NULL,
                record_hash TEXT NOT NULL,
                chain_tx TEXT,
                chain_status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL
            )
            """
        )

          
        # F7/F8: add the new columns to an existing database (old rows keep NULL = "old record")
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(audit_records)")}
        for col in ("prev_hash", "signature"):
            if col not in cols:
                conn.execute(f"ALTER TABLE audit_records ADD COLUMN {col} TEXT")

def _entry(row: sqlite3.Row) -> dict:
    return {
        "record_id": row["id"],
        **json.loads(row["record_json"]),
                "record_hash": row["record_hash"],
        "prev_hash": row["prev_hash"],
        "signature": row["signature"],
        "chain_tx": row["chain_tx"],
        "chain_status": row["chain_status"],
        "created_at": row["created_at"],
    }


def add_record(rec: AuditRecord) -> dict:
    with _db() as conn:
        conn.execute("BEGIN IMMEDIATE")  # two records at once cannot take the same previous hash
        last = conn.execute(
            "SELECT record_hash FROM audit_records ORDER BY id DESC LIMIT 1"
        ).fetchone()
        prev_hash = last["record_hash"] if last and last["record_hash"] else GENESIS_HASH
        cur = conn.execute(
            "INSERT INTO audit_records (record_json, record_hash, prev_hash, chain_status, created_at) "
            "VALUES (?, '', ?, 'pending', ?)",
            (json.dumps(rec.model_dump(), sort_keys=True), prev_hash, _now()),
        )
        rid = cur.lastrowid
        record_hash = hash_record(hashable(rid, rec))  # unchanged: the hash does not include prev_hash
        conn.execute(
            "UPDATE audit_records SET record_hash = ?, signature = ? WHERE id = ?",
            (record_hash, signing.sign(record_hash, prev_hash), rid),
        )
        row = conn.execute("SELECT * FROM audit_records WHERE id = ?", (rid,)).fetchone()
        return _entry(row)

def list_records() -> list[dict]:
    with _db() as conn:
        rows = conn.execute("SELECT * FROM audit_records ORDER BY id").fetchall()
        return [_entry(r) for r in rows]


def get_record(record_id: int) -> dict | None:
    with _db() as conn:
        row = conn.execute(
            "SELECT * FROM audit_records WHERE id = ?", (record_id,)
        ).fetchone()
        return _entry(row) if row else None


def recompute_hash(record_id: int) -> str | None:
    """Hash the record as it is stored right now (used by the integrity check)."""
    with _db() as conn:
        row = conn.execute(
            "SELECT * FROM audit_records WHERE id = ?", (record_id,)
        ).fetchone()
        if row is None:
            return None
        return hash_record({"record_id": row["id"], **json.loads(row["record_json"])})


def set_chain(record_id: int, chain_tx: str | None, status: str) -> None:
    with _db() as conn:
        conn.execute(
            "UPDATE audit_records SET chain_tx = ?, chain_status = ? WHERE id = ?",
            (chain_tx, status, record_id),
        )


def pending_records() -> list[dict]:
    with _db() as conn:
        rows = conn.execute(
            "SELECT * FROM audit_records WHERE chain_status != 'stored' ORDER BY id"
        ).fetchall()
        return [_entry(r) for r in rows]


def tamper_record(record_id: int) -> bool:
    """DEMO ONLY: change a stored record behind the app's back."""
    with _db() as conn:
        row = conn.execute(
            "SELECT record_json FROM audit_records WHERE id = ?", (record_id,)
        ).fetchone()
        if row is None:
            return False
        fields = json.loads(row["record_json"])
        fields["decision"] = "rejected" if fields["decision"] == "approved" else "approved"
        conn.execute(
            "UPDATE audit_records SET record_json = ? WHERE id = ?",
            (json.dumps(fields, sort_keys=True), record_id),
        )
        return True



def find_by_hash(prefix: str) -> dict | None:
    """G7: find a record by its full stored hash or by its first 12+ characters."""
    prefix = prefix.strip().lower()
    if len(prefix) < 12 or any(c not in "0123456789abcdef" for c in prefix):
        return None
    with _db() as conn:
        row = conn.execute(
            "SELECT * FROM audit_records WHERE record_hash LIKE ? ORDER BY id LIMIT 1",
            (prefix + "%",),
        ).fetchone()
        return _entry(row) if row else None



def delete_record(record_id: int) -> bool:
    """DEMO ONLY: cut a record out of the database."""
    with _db() as conn:
        cur = conn.execute("DELETE FROM audit_records WHERE id = ?", (record_id,))
        return cur.rowcount > 0


def forge_record(record_id: int) -> bool:
    """DEMO ONLY: an attacker edits a record AND recomputes its hash, but has no signing key."""
    if not tamper_record(record_id):
        return False
    forged = recompute_hash(record_id)
    with _db() as conn:
        conn.execute("UPDATE audit_records SET record_hash = ? WHERE id = ?", (forged, record_id))
    return True