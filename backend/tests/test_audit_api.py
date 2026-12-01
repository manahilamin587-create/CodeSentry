"""Audit API scenarios. Expected results:
S10 (API): POST /audit -> 201 and chain_status 'stored'; GET /audit/verify -> ok.
S11 (API): tamper record 2 through the demo endpoint -> verify fails and lists [2].
Mounted: the real app exposes /audit and /audit/verify.
"""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.audit import chain, store
from app.audit.router import router

BODY = {
    "finding_id": "bandit-B608-db.py-3", "file": "db.py", "diff_hash": "a" * 64,
    "test_result": "pass", "decision": "approved", "approver": "member-3",
}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DB_PATH", tmp_path / "t.db")
    monkeypatch.delenv("CHAIN_URL", raising=False)
    monkeypatch.delenv("CONTRACT_ADDRESS", raising=False)
    store.init_audit_table()
    chain.reset()
    chain.set_enabled(True)
    app = FastAPI()
    app.include_router(router)
    yield TestClient(app)
    chain.set_enabled(True)
    chain.reset()


def test_s10_post_then_verify_ok(client):
    r = client.post("/audit", json=BODY)
    assert r.status_code == 201 and r.json()["chain_status"] == "stored"
    v = client.get("/audit/verify").json()
    assert v["ok"] is True and v["checked"] == 1


def test_s11_tamper_then_verify_names_record(client):
    client.post("/audit", json=BODY)
    client.post("/audit", json={**BODY, "finding_id": "ruff-F401-x.py-1"})
    assert client.post("/audit/demo/tamper/2").status_code == 200
    v = client.get("/audit/verify").json()
    assert v["ok"] is False and v["mismatches"] == [2]


def test_bad_decision_is_422(client):
    assert client.post("/audit", json={**BODY, "decision": "maybe"}).status_code == 422


def test_real_app_mounts_audit_routes():
    from app.main import app
    paths = set(app.openapi()["paths"])
    assert "/audit" in paths and "/audit/verify" in paths