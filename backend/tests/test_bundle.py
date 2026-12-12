"""G8: the offline proof bundle. A clean export verifies OK; editing one field names that
record; removing the last record fails; the checker runs from another folder with plain python."""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.audit import service
from app.audit.export import build_bundle
from app.audit.record import AuditRecord
from app.audit.router import router

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "tools" / "verify_bundle.py"

spec = importlib.util.spec_from_file_location("verify_bundle", SCRIPT)
vb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vb)


def _fill(n=4):
    for i in range(n):
        service.create(AuditRecord(
            finding_id=f"f{i}", file="a.py", diff_hash="c" * 64,
            test_result="pass", decision="approved", approver="t",
        ))


def test_clean_bundle_verifies():
    _fill()
    ok, msg = vb.verify(build_bundle())
    assert ok and msg.startswith("OK: 4 records verified")


def test_empty_bundle_verifies():
    ok, msg = vb.verify(build_bundle())
    assert ok and msg.startswith("OK: 0 records verified")


def test_edited_field_names_the_record():
    _fill()
    b = build_bundle()
    b["records"][2]["decision"] = "rejected"
    ok, msg = vb.verify(b)
    assert not ok and msg == "ALTERED: record 3 does not match its hash"


def test_removing_the_last_record_fails():
    _fill()
    b = build_bundle()
    b["records"].pop()
    ok, msg = vb.verify(b)
    assert not ok and "ALTERED" in msg


def test_removing_a_middle_record_fails():
    _fill()
    b = build_bundle()
    del b["records"][1]
    ok, msg = vb.verify(b)
    assert not ok and "record 2 is missing" in msg


def test_swapped_order_fails():
    _fill()
    b = build_bundle()
    b["records"][0], b["records"][1] = b["records"][1], b["records"][0]
    assert vb.verify(b)[0] is False


def test_bundle_has_no_code_or_key():
    _fill(2)
    text = json.dumps(build_bundle())
    assert "diff\"" not in text and "key" not in text.replace("signatures", "")


def test_endpoint_and_script_from_another_folder(tmp_path):
    _fill(3)
    app = FastAPI()
    app.include_router(router)
    r = TestClient(app).get("/audit/export")
    assert r.status_code == 200
    assert "codesentry_audit_bundle.json" in r.headers["content-disposition"]
    f = tmp_path / "bundle.json"
    f.write_bytes(r.content)
    run = subprocess.run([sys.executable, str(SCRIPT), str(f)], cwd=tmp_path,
                         capture_output=True, text=True)
    assert run.returncode == 0 and "OK: 3 records verified" in run.stdout
    data = json.loads(f.read_text(encoding="utf-8"))
    data["records"][1]["file"] = "evil.py"
    f.write_text(json.dumps(data), encoding="utf-8")
    run = subprocess.run([sys.executable, str(SCRIPT), str(f)], cwd=tmp_path,
                         capture_output=True, text=True)
    assert run.returncode != 0 and "ALTERED: record 2 does not match" in run.stdout


def test_newest_record_deleted_from_database_is_caught_by_chain_count():
    import sqlite3
    from contextlib import closing

    from app.audit import store
    _fill(4)
    with closing(sqlite3.connect(store.DB_PATH)) as conn:
        conn.execute("DELETE FROM audit_records WHERE id = (SELECT MAX(id) FROM audit_records)")
        conn.commit()
    ok, msg = vb.verify(build_bundle())
    assert not ok and "the chain held 4 hashes" in msg

    
def test_checker_accepts_a_file_with_a_bom(tmp_path):
    _fill(2)
    f = tmp_path / "bundle_bom.json"
    f.write_text(json.dumps(build_bundle()), encoding="utf-8-sig")  # writes a BOM
    run = subprocess.run([sys.executable, str(SCRIPT), str(f)], cwd=tmp_path,
                         capture_output=True, text=True)
    assert run.returncode == 0 and "OK: 2 records verified" in run.stdout