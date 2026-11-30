import hashlib
import json

from app.audit.record import AuditRecord


def canonical_json(data: dict) -> str:
    """Sorted keys, no spaces: the same data always gives the same text."""
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def hash_record(data: dict) -> str:
    return sha256_text(canonical_json(data))


def hashable(record_id: int, rec: AuditRecord) -> dict:
    """The exact data that is hashed: the record plus its id."""
    return {"record_id": record_id, **rec.model_dump()}