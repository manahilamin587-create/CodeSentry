from app.audit import chain, signing, store
from app.audit.chain import ChainError
from app.audit.record import AuditRecord, LookupResult, VerifyItem, VerifyReport


def flush_pending() -> None:
    """Write every record that is not on the chain yet. Stops quietly if the chain is down."""
    for entry in store.pending_records():
        rid = entry["record_id"]
        try:
            if chain.read_hash(rid) is None:
                tx = chain.store_hash(rid, entry["record_hash"])
            else:
                tx = entry["chain_tx"]
        except ChainError:
            return  # keep the record queued; never lose it
        store.set_chain(rid, tx, "stored")


def create(rec: AuditRecord) -> dict:
    entry = store.add_record(rec)  # saved first, so it is never lost
    flush_pending()
    return store.get_record(entry["record_id"])


def resync_after_restart() -> None:
    """The default test chain is empty after a restart: put the original
    hashes (as recorded at creation time) back. A persistent chain is left alone."""
    if not chain.is_ephemeral():
        return
    try:
        for entry in store.list_records():
            if entry["chain_status"] == "stored" and chain.read_hash(entry["record_id"]) is None:
                chain.store_hash(entry["record_id"], entry["record_hash"])
    except ChainError:
        pass


def count_check() -> dict:
    """G9: compare how many records the database has with how many the chain holds.
    Hash links catch an edited record; only a count catches a deleted newest one."""
    records = store.list_records()
    database_count = len(records)
    stored = sum(1 for r in records if r["chain_status"] == "stored")
    try:
        chain_count = chain.read_count()
    except ChainError:
        return {"database_count": database_count, "chain_count": None, "match": None}
    return {
        "database_count": database_count,
        "chain_count": chain_count,
        # records still waiting for the chain are not expected on it yet
        "match": chain_count == stored,
    }


BAD = ("mismatch", "broken-link", "bad-signature")


def _signature_state(entry: dict, linked_started: bool) -> str:
    """valid, invalid or unsigned. Only a record made before the upgrade may be unsigned,
    and only while no signed record exists before it."""
    if entry.get("signature"):
        ok = signing.verify(entry["record_hash"], entry.get("prev_hash"), entry["signature"])
        return "valid" if ok else "invalid"
    if entry.get("prev_hash") or linked_started:
        return "invalid"  # a record after the upgrade must carry a signature
    return "unsigned"


def _link_state(entry: dict, previous: tuple[int, str] | None, linked_started: bool) -> tuple[str, str]:
    """Does this record follow the one before it? Returns (ok|broken|legacy, reason)."""
    rid = entry["record_id"]
    if previous is not None and rid - previous[0] > 1:
        first, last = previous[0] + 1, rid - 1
        gap = f"Record {first} is" if first == last else f"Records {first} to {last} are"
        return "broken", f"{gap} missing: removed from the database."
    prev_hash = entry.get("prev_hash")
    if not prev_hash:
        if linked_started:
            return "broken", "This record has no link to the record before it."
        return "legacy", ""  # made before hash links existed
    if previous is None:
        if prev_hash == store.GENESIS_HASH:
            return "ok", ""
        return "broken", "The records before this one are missing."
    if prev_hash != previous[1]:
        return "broken", f"This record does not follow record {previous[0]}: the chain of hashes is cut."
    return "ok", ""


def _check_one(entry: dict, previous: tuple[int, str] | None, linked_started: bool) -> VerifyItem:
    rid = entry["record_id"]
    sig = _signature_state(entry, linked_started)
    link, link_reason = _link_state(entry, previous, linked_started)
    base = {"record_id": rid, "signature": sig, "link": link}

    recomputed = store.recompute_hash(rid)
    if recomputed != entry["record_hash"]:
        return VerifyItem(
            **base, status="mismatch",
            reason="The record no longer matches the hash made when it was recorded.",
        )
    if sig == "invalid":
        return VerifyItem(
            **base, status="bad-signature",
            reason="The signature is wrong or missing: this record was not made by CodeSentry.",
        )
    if link == "broken":
        return VerifyItem(**base, status="broken-link", reason=link_reason)
    try:
        on_chain = chain.read_hash(rid)
    except ChainError:
        return VerifyItem(**base, status="chain_unreachable", reason="Chain not reachable.")
    if on_chain is None:
        if entry["chain_status"] == "stored":
            return VerifyItem(
                **base, status="mismatch",
                reason="No hash for this record was found on the chain.",
            )
        return VerifyItem(**base, status="pending", reason="Waiting to be written to the chain.")
    if on_chain != recomputed:
        return VerifyItem(
            **base, status="mismatch", reason="The hash on the chain differs from the record.",
        )
    return VerifyItem(**base, status="ok")


def verify_all() -> VerifyReport:
    items: list[VerifyItem] = []
    previous: tuple[int, str] | None = None
    linked_started = False  # becomes True at the first record that has a prev_hash
    for entry in store.list_records():
        items.append(_check_one(entry, previous, linked_started))
        previous = (entry["record_id"], entry["record_hash"])
        linked_started = linked_started or bool(entry.get("prev_hash"))
    reachable = not any(i.status == "chain_unreachable" for i in items)

    bad = [i.record_id for i in items if i.status in BAD]
    kinds = {i.status for i in items if i.status in BAD}
    counts = count_check()
    count_bad = counts["match"] is False
    if "mismatch" in kinds:
        status, message = "mismatch", f"{len(bad)} record(s) do not match their hash."
    elif "bad-signature" in kinds:
        status, message = "bad-signature", f"{len(bad)} record(s) have a wrong or missing signature."
    elif "broken-link" in kinds:
        status, message = "broken-link", "The chain of hashes is cut: a record was removed."
    elif count_bad:
        status = "count-mismatch"
        message = (f"Database has {counts['database_count']} records, "
                   f"chain has {counts['chain_count']}.")
    elif not reachable:
        status, message = "chain_unreachable", "Chain not reachable."
    else:
        status, message = "ok", "All records match."
    return VerifyReport(
        ok=not bad and not count_bad, chain_reachable=reachable, checked=len(items),
        mismatches=bad, results=items,
        database_count=counts["database_count"], chain_count=counts["chain_count"],
        count_match=counts["match"], status=status, message=message,
    )

def lookup(record_hash: str) -> LookupResult:
    """G7: look a record up by its hash (full, or the first 12 characters)."""
    entry = store.find_by_hash(record_hash)
    if entry is None:
        return LookupResult(
            status="not-found", message="No record with this hash exists in this system.",
        )
    rid = entry["record_id"]
    recomputed = store.recompute_hash(rid)
    try:
        chain_hash = chain.read_hash(rid)
    except ChainError:
        chain_hash = None
    ok = recomputed == entry["record_hash"]
    return LookupResult(
        status="ok" if ok else "altered",
        message=("The record exists and its hash recomputes correctly." if ok else
                 "The record exists, but its stored content no longer matches its hash."),
        record_id=rid, record_hash=entry["record_hash"], recomputed_hash=recomputed,
        diff_hash=entry["diff_hash"], finding_id=entry["finding_id"], file=entry["file"],
        decision=entry["decision"], test_result=entry["test_result"],
        approver=entry["approver"], timestamp=entry["timestamp"],
        chain_status=entry["chain_status"], chain_hash=chain_hash,
        signature_check=_signature_state(entry, linked_started=False),
    )