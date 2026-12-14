import json
import os

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response

from app.audit import chain, export, service, store
from app.audit.record import AuditEntry, AuditRecord, LookupResult, VerifyReport

store.init_audit_table()
service.resync_after_restart()

router = APIRouter(prefix="/audit", tags=["audit"])
@router.get("/export")
def export_bundle():
    """G8: download every record with its hashes so it can be re-checked offline."""
    body = json.dumps(export.build_bundle(), indent=2, ensure_ascii=False)
    return Response(
        content=body, media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="codesentry_audit_bundle.json"'},
    )

@router.get("/lookup/{record_hash}", response_model=LookupResult)
def lookup_record(record_hash: str):
    """G7: anyone holding a record hash (full or first 12 characters) can check it."""
    return service.lookup(record_hash)

@router.post("", response_model=AuditEntry, status_code=201)
def create_audit_record(rec: AuditRecord):
    return service.create(rec)


@router.get("", response_model=list[AuditEntry])
def list_audit_records():
    return store.list_records()


# Registered before any /{id} route so "verify" is never read as an id.
@router.get("/verify", response_model=VerifyReport)
def verify_audit_records():
    return service.verify_all()


@router.post("/retry", response_model=list[AuditEntry])
def retry_pending():
    service.flush_pending()
    return store.list_records()


def _require_demo_mode() -> None:
    flag = os.getenv("CODESENTRY_DEMO_MODE", "true").strip().lower()
    if flag in {"false", "0", "off", "no"}:
        raise HTTPException(
            status_code=403,
            detail="Demo audit endpoints are disabled (CODESENTRY_DEMO_MODE=false).",
        )


@router.post("/demo/tamper/{record_id}")
def demo_tamper(record_id: int):
    """DEMO ONLY: alters a stored record so the integrity check fails."""
    _require_demo_mode()
    if not store.tamper_record(record_id):
        raise HTTPException(status_code=404, detail="Record not found")
    return {"record_id": record_id, "message": "Record altered (demo)."}

@router.post("/demo/delete/{record_id}")
def demo_delete(record_id: int):
    """DEMO ONLY: removes a stored record so the hash link breaks."""
    _require_demo_mode()
    if not store.delete_record(record_id):
        raise HTTPException(status_code=404, detail="Record not found")
    return {"record_id": record_id, "message": "Record deleted (demo)."}


@router.post("/demo/forge/{record_id}")
def demo_forge(record_id: int):
    """DEMO ONLY: edits a record and recomputes its hash, without the signing key."""
    _require_demo_mode()
    if not store.forge_record(record_id):
        raise HTTPException(status_code=404, detail="Record not found")
    return {"record_id": record_id, "message": "Record forged (demo): hash recomputed, signature not."}
@router.post("/demo/chain/{state}")
def demo_chain(state: str):
    """DEMO ONLY: /audit/demo/chain/off simulates a stopped chain, /on restores it."""
    _require_demo_mode()
    chain.set_enabled(state == "on")
    return {"chain_enabled": chain.is_enabled()}