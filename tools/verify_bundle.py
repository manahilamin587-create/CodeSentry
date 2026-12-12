#!/usr/bin/env python3
"""Re-check a CodeSentry audit bundle on any computer.

Uses only the Python standard library. No server, no network, no CodeSentry code.

    python tools/verify_bundle.py codesentry_audit_bundle.json

Prints  OK: N records verified   or   ALTERED: record 17 does not match
and exits with a non-zero code when anything fails.
"""
import hashlib
import json
import os
import sys

GENESIS = "0" * 64
FIELDS = ("finding_id", "file", "diff_hash", "test_result", "decision", "approver", "timestamp")


def _sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _record_hash(rec):
    data = {"record_id": rec["record_id"]}
    data.update({k: rec[k] for k in FIELDS})
    text = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return _sha(text)


def verify(bundle):
    """Return (ok, message). Never raises on a damaged bundle."""
    try:
        records = bundle["records"]
        prev = GENESIS
        expected_id = 1
        stored = 0
        for rec in records:
            rid = rec["record_id"]
            if rid != expected_id:
                return False, (f"ALTERED: record {expected_id} is missing "
                               f"(found record {rid} instead)")
            if _record_hash(rec) != rec["record_hash"]:
                return False, f"ALTERED: record {rid} does not match its hash"
            if rec["prev_hash"] != prev:
                return False, f"ALTERED: record {rid} does not link to the record before it"
            prev = _sha(prev + rec["record_hash"])
            if rec.get("chain_status") == "stored":
                stored += 1
            expected_id += 1
        if bundle["count"] != len(records):
            return False, (f"ALTERED: count says {bundle['count']} "
                           f"but the bundle holds {len(records)} records")
        if bundle["final_hash"] != prev:
            return False, "ALTERED: the final hash does not match (a record was removed or changed)"
        chain_count = bundle.get("chain_count")
        if chain_count is not None and chain_count != stored:
            return False, (f"ALTERED: the chain held {chain_count} hashes at export "
                           f"but the bundle has {stored} stored records")
    except (KeyError, TypeError, AttributeError) as e:
        return False, f"ALTERED: the bundle is damaged ({type(e).__name__}: {e})"
    if os.environ.get("CODESENTRY_SIGNING_KEY"):
        note = " (signatures: this bundle carries none, nothing to check)"
    else:
        note = " (signatures not checked: CODESENTRY_SIGNING_KEY is not set)"
    return True, f"OK: {len(records)} records verified{note}"


def main(argv):
    if len(argv) != 2:
        print("usage: python tools/verify_bundle.py <bundle.json>")
        return 2
    try:
        with open(argv[1], encoding="utf-8-sig") as f:
            bundle = json.load(f)
    except (OSError, ValueError) as e:
        print(f"ALTERED: cannot read the bundle ({e})")
        return 1
    ok, message = verify(bundle)
    print(message)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))