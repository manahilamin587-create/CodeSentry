"""G9: the count check. Matching counts -> match True; deleting the newest
database row -> match False and status 'count-mismatch'."""
import sqlite3
from contextlib import closing

from app.audit import service, store
from app.audit.record import AuditRecord


def _add(n):
    for i in range(n):
        service.create(AuditRecord(
            finding_id=f"f{i}", file="a.py", diff_hash="a" * 64,
            test_result="pass", decision="approved", approver="t",
        ))


def test_matching_counts():
    _add(3)
    c = service.count_check()
    assert c == {"database_count": 3, "chain_count": 3, "match": True}
    r = service.verify_all()
    assert r.ok is True and r.status == "ok" and r.database_count == 3


def test_deleting_newest_record_is_caught():
    _add(3)
    with closing(sqlite3.connect(store.DB_PATH)) as conn:
        conn.execute("DELETE FROM audit_records WHERE id = (SELECT MAX(id) FROM audit_records)")
        conn.commit()
    c = service.count_check()
    assert c["match"] is False and c["database_count"] == 2 and c["chain_count"] == 3
    r = service.verify_all()
    assert r.ok is False and r.status == "count-mismatch"
    assert r.message == "Database has 2 records, chain has 3."
    assert r.mismatches == []  # hash links alone see nothing wrong


def test_chain_down_gives_no_verdict():
    from app.audit import chain
    _add(2)
    chain.set_enabled(False)
    c = service.count_check()
    assert c["match"] is None and c["chain_count"] is None