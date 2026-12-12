"""G8: build the offline proof bundle.

The bundle holds every audit record in order with its hash and a prev_hash link,
the record count, the number of hashes the chain held at export time, and a final
hash. tools/verify_bundle.py re-checks all of it with the Python standard library only.
It never contains code, a diff or a signing key.
"""
from datetime import datetime, timezone

from app.audit import chain, store
from app.audit.chain import ChainError
from app.audit.hashing import sha256_text

FORMAT = "codesentry-audit-bundle-1"
GENESIS = "0" * 64  # prev_hash of the first record
FIELDS = ("finding_id", "file", "diff_hash", "test_result", "decision", "approver", "timestamp")


def link_hash(prev_hash: str, record_hash: str) -> str:
    """The running chain hash: sha256(prev_hash + record_hash)."""
    return sha256_text(prev_hash + record_hash)


def build_bundle() -> dict:
    records = []
    prev = GENESIS
    for entry in store.list_records():
        records.append({
            "record_id": entry["record_id"],
            **{k: entry[k] for k in FIELDS},
            "record_hash": entry["record_hash"],
            "prev_hash": prev,
            "chain_status": entry["chain_status"],
        })
        prev = link_hash(prev, entry["record_hash"])
    try:
        chain_count = chain.read_count()
    except ChainError:
        chain_count = None
    return {
        "format": FORMAT,
        "exported_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "count": len(records),
        "chain_count": chain_count,
        "final_hash": prev,
        "signatures": "not included (no signature data exists in this version)",
        "records": records,
    }