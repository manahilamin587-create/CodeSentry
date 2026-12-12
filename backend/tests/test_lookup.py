"""G7: look a record up by hash. ok / altered / not-found, a 12-character prefix works,
and the reply never contains code or a diff."""
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.audit import service, store
from app.audit.record import AuditRecord
from app.audit.router import router


def _make(i=0):
    return service.create(AuditRecord(
        finding_id=f"f{i}", file="a.py", diff_hash="b" * 64,
        test_result="pass", decision="approved", approver="t",
    ))


def test_real_record_is_ok():
    e = _make()
    r = service.lookup(e["record_hash"])
    assert r.status == "ok" and r.record_id == e["record_id"]
    assert r.decision == "approved" and r.test_result == "pass"
    assert r.chain_hash == e["record_hash"]


def test_altered_record_is_reported():
    e = _make()
    store.tamper_record(e["record_id"])
    r = service.lookup(e["record_hash"])
    assert r.status == "altered" and r.record_id == e["record_id"]
    assert r.recomputed_hash != r.record_hash


def test_random_hash_is_not_found():
    _make()
    assert service.lookup("f" * 64).status == "not-found"
    assert service.lookup("nothex!!nothex").status == "not-found"
    assert service.lookup("abc").status == "not-found"  # too short


def test_twelve_character_prefix_finds_the_record():
    e = _make()
    assert service.lookup(e["record_hash"][:12]).status == "ok"
    assert service.lookup(e["record_hash"][:12].upper()).status == "ok"


def test_endpoint_and_no_code_in_reply():
    e = _make()
    app = FastAPI()
    app.include_router(router)
    body = TestClient(app).get(f"/audit/lookup/{e['record_hash']}")
    assert body.status_code == 200 and body.json()["status"] == "ok"
    assert not ({"diff", "code", "code_snippet", "patch"} & set(body.json()))
    assert TestClient(app).get("/audit/lookup/" + "0" * 64).json()["status"] == "not-found"