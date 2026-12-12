from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class AuditRecord(BaseModel):
    """What the client sends. record_id is assigned by the server."""

    finding_id: str
    file: str
    diff_hash: str = Field(description="SHA-256 (hex) of the proposed diff text")
    test_result: str = Field(
        default="not-run",
        description="pass, fail, no-tests, not-run or error (shown exactly as the runner reports it)",
    )
    decision: Literal["approved", "rejected", "rolled-back"]
    approver: str
    timestamp: str = Field(default_factory=_now)


class AuditEntry(AuditRecord):
    """A stored record as returned by the API."""

    record_id: int
    record_hash: str
    prev_hash: str | None = None  # hash of the record before this one (None = old record)
    signature: str | None = None  # HMAC of the record hash and prev_hash (None = old record)
    chain_tx: str | None = None
    chain_status: str = "pending"  # pending, stored, or failed
    created_at: str


class VerifyItem(BaseModel):
    record_id: int
    status: Literal[
        "ok", "mismatch", "broken-link", "bad-signature", "pending", "chain_unreachable"
    ]
    reason: str = ""
    signature: Literal["valid", "invalid", "unsigned"] = "unsigned"
    link: Literal["ok", "broken", "legacy"] = "legacy"


class VerifyReport(BaseModel):
    ok: bool  # True when no record is alteredNone
    chain_reachable: bool
    checked: int
    mismatches: list[int]
    results: list[VerifyItem]
    # G9: optional count check (anything that reads /audit/verify today keeps working)
    database_count: int | None = None
    chain_count: int | None = None
    count_match: bool | None = None
    status: str = ""  # ok, mismatch, count-mismatch, chain_unreachable
    message: str = ""



class LookupResult(BaseModel):
    """G7: what the public verify page may see. Hashes and facts only - never code or a diff."""

    status: Literal["ok", "altered", "not-found"]
    message: str = ""
    record_id: int | None = None
    record_hash: str | None = None  # the hash that was stored when the record was made
    recomputed_hash: str | None = None  # the hash of the record as it is stored now
    diff_hash: str | None = None
    finding_id: str | None = None
    file: str | None = None
    decision: str | None = None
    test_result: str | None = None
    approver: str | None = None
    timestamp: str | None = None
    chain_status: str | None = None
    chain_hash: str | None = None  # hash read from the chain (None if unreachable or absent)
    signature_check: str | None = None  # filled in when F8 (signatures) exists