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
    chain_tx: str | None = None
    chain_status: str = "pending"  # pending, stored, or failed
    created_at: str


class VerifyItem(BaseModel):
    record_id: int
    status: Literal["ok", "mismatch", "pending", "chain_unreachable"]
    reason: str = ""


class VerifyReport(BaseModel):
    ok: bool  # True when no record is altered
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