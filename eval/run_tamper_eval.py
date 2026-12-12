"""Tamper evaluation (Member 3, Taskbook 3).

Makes 10 changes to a temporary copy of the audit data and asks three checks which ones
they notice:
  hash links  = GET /audit/verify logic   (each record against its stored and on-chain hash)
  count check = database count against chain count (G9)
  bundle      = tools/verify_bundle.py (G8), in two ways:
      bundle_from_db   - the bundle is exported AFTER the database was changed
      bundle_edited    - a clean bundle is exported first, then the same change is made in the JSON

4 edited fields, 3 deleted records (2 from the middle, 1 newest), 3 swapped orders.
Run from the repo root:   python eval/run_tamper_eval.py
Output: eval/tamper_results.csv   (uses a temporary database; your real one is untouched)
"""
import copy
import csv
import importlib.util
import json
import sqlite3
import sys
import tempfile
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.audit import chain, service, store  # noqa: E402
from app.audit.export import build_bundle  # noqa: E402
from app.audit.record import AuditRecord  # noqa: E402

spec = importlib.util.spec_from_file_location("verify_bundle", ROOT / "tools" / "verify_bundle.py")
vb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vb)

TOTAL = 20

# (name, kind, argument)
CASES = [
    ("edit decision of record 4", "edit", (4, "decision", "rejected")),
    ("edit test_result of record 9", "edit", (9, "test_result", "pass")),
    ("edit approver of record 13", "edit", (13, "approver", "someone-else")),
    ("edit file of record 18", "edit", (18, "file", "other_file.py")),
    ("delete middle record 7", "delete", 7),
    ("delete middle record 12", "delete", 12),
    ("delete newest record 20", "delete", 20),
    ("swap records 3 and 4", "swap", (3, 4)),
    ("swap records 8 and 15", "swap", (8, 15)),
    ("swap records 19 and 20", "swap", (19, 20)),
]


def _fresh_data():
    store.init_audit_table()
    chain.reset()
    chain.set_enabled(True)
    for i in range(1, TOTAL + 1):
        service.create(AuditRecord(
            finding_id=f"eval-finding-{i}", file=f"file_{i}.py", diff_hash=f"{i:064x}",
            test_result="no-tests" if i % 3 == 0 else "pass",
            decision="approved" if i % 2 else "rejected", approver="eval",
        ))


def _change_db(kind, arg):
    with closing(sqlite3.connect(store.DB_PATH)) as conn:
        if kind == "edit":
            rid, field, value = arg
            row = conn.execute("SELECT record_json FROM audit_records WHERE id=?", (rid,)).fetchone()
            data = json.loads(row[0])
            data[field] = value if data[field] != value else value + "-x"
            conn.execute("UPDATE audit_records SET record_json=? WHERE id=?",
                         (json.dumps(data, sort_keys=True), rid))
        elif kind == "delete":
            conn.execute("DELETE FROM audit_records WHERE id=?", (arg,))
        elif kind == "swap":
            a, b = arg
            ra = conn.execute("SELECT record_json, record_hash, chain_tx FROM audit_records WHERE id=?", (a,)).fetchone()
            rb = conn.execute("SELECT record_json, record_hash, chain_tx FROM audit_records WHERE id=?", (b,)).fetchone()
            conn.execute("UPDATE audit_records SET record_json=?, record_hash=?, chain_tx=? WHERE id=?", (*rb, a))
            conn.execute("UPDATE audit_records SET record_json=?, record_hash=?, chain_tx=? WHERE id=?", (*ra, b))
        conn.commit()


def _change_bundle(bundle, kind, arg):
    b = copy.deepcopy(bundle)
    recs = b["records"]
    if kind == "edit":
        rid, field, value = arg
        rec = next(r for r in recs if r["record_id"] == rid)
        rec[field] = value if rec[field] != value else value + "-x"
    elif kind == "delete":
        b["records"] = [r for r in recs if r["record_id"] != arg]
    elif kind == "swap":
        a, c = arg
        ia = next(i for i, r in enumerate(recs) if r["record_id"] == a)
        ic = next(i for i, r in enumerate(recs) if r["record_id"] == c)
        recs[ia], recs[ic] = recs[ic], recs[ia]
    return b


def main() -> dict:
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        for n, (name, kind, arg) in enumerate(CASES, 1):
            store.DB_PATH = Path(tmp) / f"case_{n}.db"
            _fresh_data()
            clean_bundle = build_bundle()
            _change_db(kind, arg)
            links = bool(service.verify_all().mismatches)
            count = service.count_check()["match"] is False
            from_db = not vb.verify(build_bundle())[0]
            edited = not vb.verify(_change_bundle(clean_bundle, kind, arg))[0]
            rows.append([n, name, kind, int(links), int(count), int(from_db), int(edited)])

        # control: nothing changed must raise no alarm in any check
        store.DB_PATH = Path(tmp) / "control.db"
        _fresh_data()
        clean = build_bundle()
        control = [int(bool(service.verify_all().mismatches)),
                   int(service.count_check()["match"] is False),
                   int(not vb.verify(build_bundle())[0]), int(not vb.verify(clean)[0])]

    out = ROOT / "eval" / "tamper_results.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["case", "change", "kind", "hash_links", "count_check",
                    "bundle_from_db", "bundle_edited_after_export"])
        w.writerows(rows)
    totals = [sum(r[i] for r in rows) for i in (3, 4, 5, 6)]
    print(f"{'#':>2}  {'change':<28} links count bundle_db bundle_edit")
    for r in rows:
        print(f"{r[0]:>2}  {r[1]:<28} {r[3]:^5} {r[4]:^5} {r[5]:^9} {r[6]:^11}")
    print(f"Caught of {len(rows)}: hash links {totals[0]}, count check {totals[1]}, "
          f"bundle (from changed database) {totals[2]}, bundle (edited after export) {totals[3]}")
    print(f"False alarms on 1 untouched control set: {control} (all four must be 0)")
    print(f"Wrote {out}")
    return {"totals": totals, "control": control}


if __name__ == "__main__":
    main()