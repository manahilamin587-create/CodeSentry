"""F7 hash links and F8 signatures. Expected results:
S15: delete a middle record, then verify -> broken-link on the record after the gap,
     and the message names the missing record.
S16: records made before the upgrade (no prev_hash, no signature) still verify as ok.
S17: edit a record and recompute its hash (no signing key) -> bad-signature, record named.
Also: a rewritten link is caught by the signature, and a removed signature cannot hide a record.
"""
import json
import sqlite3

from app.audit import service, signing, store
from app.audit.hashing import hash_record, hashable
from app.audit.record import AuditRecord


def make_record(**over) -> AuditRecord:
    data = dict(
        finding_id="bandit-B608-db.py-3", file="db.py", diff_hash="a" * 64,
        test_result="pass", decision="approved", approver="member-3",
        timestamp="2026-12-12T10:00:00+00:00",
    )
    data.update(over)
    return AuditRecord(**data)


def three_records():
    return [service.create(make_record(finding_id=f"f-{i}")) for i in range(3)]


def sql(query, *args):
    conn = sqlite3.connect(store.DB_PATH)
    conn.execute(query, args)
    conn.commit()
    conn.close()


def test_records_are_linked_and_signed():
    a, b, c = three_records()
    assert a["prev_hash"] == store.GENESIS_HASH
    assert b["prev_hash"] == a["record_hash"]
    assert c["prev_hash"] == b["record_hash"]
    assert all(r["signature"] for r in (a, b, c))
    report = service.verify_all()
    assert report.ok and [i.status for i in report.results] == ["ok"] * 3


def test_record_hash_is_unchanged_by_the_link():
    """The bundle checker (tools/verify_bundle.py) recomputes this hash without prev_hash."""
    a, b, c = three_records()
    assert b["record_hash"] == hash_record(hashable(b["record_id"], make_record(finding_id="f-1", timestamp=b["timestamp"])))


def test_s15_delete_middle_record_breaks_link_and_names_it():
    a, b, c = three_records()
    assert store.delete_record(b["record_id"])
    report = service.verify_all()
    assert not report.ok
    assert report.mismatches == [c["record_id"]]
    bad = report.results[-1]
    assert bad.status == "broken-link" and bad.link == "broken"
    assert str(b["record_id"]) in bad.reason  # names the missing record
    assert report.status == "broken-link"


def test_delete_first_record_is_caught():
    a, b, c = three_records()
    store.delete_record(a["record_id"])
    assert service.verify_all().mismatches == [b["record_id"]]


def test_rewriting_a_link_without_the_key_is_caught_by_the_signature():
    a, b, c = three_records()
    store.delete_record(b["record_id"])
    sql("UPDATE audit_records SET prev_hash = ? WHERE id = ?", a["record_hash"], c["record_id"])
    report = service.verify_all()
    last = report.results[-1]
    assert last.status == "bad-signature" and last.signature == "invalid"


def test_s16_records_from_before_the_upgrade_still_verify():
    rec = make_record()
    sql("INSERT INTO audit_records (record_json, record_hash, chain_status, created_at) "
        "VALUES (?, '', 'pending', 'x')", json.dumps(rec.model_dump(), sort_keys=True))
    old = store.list_records()[0]
    old_hash = hash_record(hashable(old["record_id"], rec))
    sql("UPDATE audit_records SET record_hash = ? WHERE id = ?", old_hash, old["record_id"])
    service.flush_pending()
    new = service.create(make_record(finding_id="after-upgrade"))
    assert new["prev_hash"] == old_hash  # the first new record links to the last old one
    report = service.verify_all()
    assert report.ok
    assert report.results[0].status == "ok"
    assert report.results[0].signature == "unsigned" and report.results[0].link == "legacy"
    assert report.results[1].signature == "valid" and report.results[1].link == "ok"


def test_an_old_style_record_after_a_signed_one_is_not_accepted():
    a, b, c = three_records()
    sql("UPDATE audit_records SET prev_hash = NULL, signature = NULL WHERE id = ?", c["record_id"])
    last = service.verify_all().results[-1]
    assert last.status == "bad-signature"


def test_s17_forged_record_without_key_gives_bad_signature():
    a, b, c = three_records()
    assert store.forge_record(b["record_id"])
    report = service.verify_all()
    assert not report.ok
    forged = [i for i in report.results if i.record_id == b["record_id"]][0]
    assert forged.status == "bad-signature" and forged.signature == "invalid"
    assert b["record_id"] in report.mismatches


def test_removing_a_signature_does_not_hide_a_new_record():
    a, b, c = three_records()
    sql("UPDATE audit_records SET signature = NULL WHERE id = ?", b["record_id"])
    item = [i for i in service.verify_all().results if i.record_id == b["record_id"]][0]
    assert item.status == "bad-signature"


def test_sign_and_verify():
    sig = signing.sign("a" * 64, "b" * 64)
    assert signing.verify("a" * 64, "b" * 64, sig)
    assert not signing.verify("a" * 64, "c" * 64, sig)  # a different previous hash
    assert not signing.verify("d" * 64, "b" * 64, sig)  # a different record hash
    assert not signing.verify("a" * 64, "b" * 64, None)


def test_plain_edit_is_still_reported_as_mismatch():
    a, b, c = three_records()
    store.tamper_record(b["record_id"])
    report = service.verify_all()
    assert report.mismatches == [b["record_id"]]
    assert report.results[1].status == "mismatch" and report.status == "mismatch"


def test_lookup_reports_the_signature():
    a, b, c = three_records()
    assert service.lookup(b["record_hash"]).signature_check == "valid"