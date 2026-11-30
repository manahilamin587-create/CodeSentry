from app.audit import chain, store
from app.audit.chain import ChainError
from app.audit.record import AuditRecord, VerifyItem, VerifyReport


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


def verify_all() -> VerifyReport:
    items: list[VerifyItem] = []
    reachable = True
    for entry in store.list_records():
        rid = entry["record_id"]
        recomputed = store.recompute_hash(rid)
        if recomputed != entry["record_hash"]:
            items.append(VerifyItem(
                record_id=rid, status="mismatch",
                reason="The record no longer matches the hash made when it was recorded.",
            ))
            continue
        try:
            on_chain = chain.read_hash(rid)
        except ChainError:
            reachable = False
            items.append(VerifyItem(
                record_id=rid, status="chain_unreachable", reason="Chain not reachable.",
            ))
            continue
        if on_chain is None:
            if entry["chain_status"] == "stored":
                items.append(VerifyItem(
                    record_id=rid, status="mismatch",
                    reason="No hash for this record was found on the chain.",
                ))
            else:
                items.append(VerifyItem(
                    record_id=rid, status="pending",
                    reason="Waiting to be written to the chain.",
                ))
        elif on_chain != recomputed:
            items.append(VerifyItem(
                record_id=rid, status="mismatch",
                reason="The hash on the chain differs from the record.",
            ))
        else:
            items.append(VerifyItem(record_id=rid, status="ok"))
    bad = [i.record_id for i in items if i.status == "mismatch"]
    return VerifyReport(
        ok=not bad, chain_reachable=reachable, checked=len(items),
        mismatches=bad, results=items,
    )