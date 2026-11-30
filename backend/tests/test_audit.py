"""Audit tests. Expected results:
- the same record always gives the same hash, whatever the key order
- changing any field changes the hash
- a stored record's hash matches a recomputation
- editing a stored record directly makes the recomputed hash differ (tamper detected)
"""
import sqlite3

import pytest

from app.audit import hashing, store
from app.audit.record import AuditRecord


def make_record(**over) -> AuditRecord:
    data = dict(
        finding_id="bandit-B608-db.py-3",
        file="db.py",
        diff_hash="a" * 64,
        test_result="pass",
        decision="approved",
        approver="member-3",
        timestamp="2026-12-01T10:00:00+00:00",
    )
    data.update(over)
    return AuditRecord(**data)


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DB_PATH", tmp_path / "test.db")
    store.init_audit_table()


def test_same_record_same_hash():
    a = hashing.hash_record(hashing.hashable(1, make_record()))
    b = hashing.hash_record(hashing.hashable(1, make_record()))
    assert a == b and len(a) == 64


def test_key_order_does_not_matter():
    assert hashing.hash_record({"a": 1, "b": 2}) == hashing.hash_record({"b": 2, "a": 1})


def test_any_change_changes_hash():
    base = hashing.hash_record(hashing.hashable(1, make_record()))
    assert base != hashing.hash_record(hashing.hashable(1, make_record(decision="rejected")))
    assert base != hashing.hash_record(hashing.hashable(2, make_record()))


def test_stored_record_hash_matches_recomputation():
    entry = store.add_record(make_record())
    assert entry["record_hash"] == store.recompute_hash(entry["record_id"])


def test_tampering_is_detected():
    entry = store.add_record(make_record())
    conn = sqlite3.connect(store.DB_PATH)
    conn.execute(
        "UPDATE audit_records SET record_json = replace(record_json, 'approved', 'rejected') WHERE id = ?",
        (entry["record_id"],),
    )
    conn.commit()
    conn.close()
    assert store.recompute_hash(entry["record_id"]) != entry["record_hash"]


def test_invalid_decision_is_refused():
    with pytest.raises(Exception):
        make_record(decision="maybe")