"""Chain scenarios. Expected results:
S10: record a decision, then verify -> hash stored on the chain, check says ok.
S11: edit a stored record, then verify -> check fails and names that record.
S14: chain stopped while recording -> record is queued (not lost), and is
     written to the chain once it is back; verify then says ok.
"""
import pytest

from app.audit import chain, service, store
from app.audit.record import AuditRecord


def make_record(**over) -> AuditRecord:
    data = dict(
        finding_id="bandit-B608-db.py-3", file="db.py", diff_hash="a" * 64,
        test_result="pass", decision="approved", approver="member-3",
        timestamp="2026-12-01T10:00:00+00:00",
    )
    data.update(over)
    return AuditRecord(**data)


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DB_PATH", tmp_path / "test.db")
    monkeypatch.delenv("CHAIN_URL", raising=False)
    monkeypatch.delenv("CONTRACT_ADDRESS", raising=False)
    store.init_audit_table()
    chain.reset()
    chain.set_enabled(True)
    yield
    chain.set_enabled(True)
    chain.reset()


def test_s10_record_then_verify_ok():
    entry = service.create(make_record())
    assert entry["chain_status"] == "stored" and entry["chain_tx"]
    assert chain.read_hash(entry["record_id"]) == entry["record_hash"]
    report = service.verify_all()
    assert report.ok and report.mismatches == []
    assert report.results[0].status == "ok"


def test_s11_tamper_then_verify_names_record():
    service.create(make_record())
    second = service.create(make_record(finding_id="ruff-F401-bugs.py-1"))
    service.create(make_record(finding_id="mypy-x-utils.py-9"))
    assert store.tamper_record(second["record_id"])
    report = service.verify_all()
    assert not report.ok
    assert report.mismatches == [second["record_id"]]


def test_s11_tamper_with_both_record_and_its_hash_is_still_caught():
    import sqlite3
    entry = service.create(make_record())
    store.tamper_record(entry["record_id"])
    forged = store.recompute_hash(entry["record_id"])
    conn = sqlite3.connect(store.DB_PATH)
    conn.execute("UPDATE audit_records SET record_hash = ? WHERE id = ?", (forged, entry["record_id"]))
    conn.commit()
    conn.close()
    report = service.verify_all()
    assert report.mismatches == [entry["record_id"]]  # the chain still holds the original


def test_s14_chain_down_record_is_queued_then_flushed():
    chain.set_enabled(False)
    entry = service.create(make_record())
    assert entry["chain_status"] == "pending"  # saved, not lost
    assert service.verify_all().chain_reachable is False
    chain.set_enabled(True)
    service.flush_pending()
    assert store.get_record(entry["record_id"])["chain_status"] == "stored"
    assert service.verify_all().ok


def test_restart_re_anchors_stored_hashes():
    entry = service.create(make_record())
    chain.reset()  # simulates a backend restart: the test chain is empty again
    service.resync_after_restart()
    assert chain.read_hash(entry["record_id"]) == entry["record_hash"]
    assert service.verify_all().ok