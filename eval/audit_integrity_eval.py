"""Audit-record integrity metric (Member 3).

Writes 20 records, tampers with 5 at random, runs the integrity check and counts:
  detected      = tampered records the check reported as altered   (target 5 of 5)
  false_alarms  = untouched records reported as altered            (target 0 of 15)

Run from the repo root:   python eval/audit_integrity_eval.py
Output: eval/audit_results.csv   (uses a temporary database; your real one is untouched)
"""
import csv
import random
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.audit import chain, service, store  # noqa: E402
from app.audit.record import AuditRecord  # noqa: E402

TOTAL, TAMPERED = 20, 5


def main(seed: int | None = None) -> dict:
    rng = random.Random(seed)
    with tempfile.TemporaryDirectory() as tmp:
        store.DB_PATH = Path(tmp) / "eval.db"
        store.init_audit_table()
        chain.reset()
        chain.set_enabled(True)

        for i in range(1, TOTAL + 1):
            service.create(AuditRecord(
                finding_id=f"eval-finding-{i}", file=f"file_{i}.py",
                diff_hash=f"{i:064x}", test_result=rng.choice(["pass", "fail", "no-tests"]),
                decision=rng.choice(["approved", "rejected", "rolled-back"]), approver="eval",
            ))

        victims = sorted(rng.sample(range(1, TOTAL + 1), TAMPERED))
        for rid in victims:
            store.tamper_record(rid)

        report = service.verify_all()
        flagged = set(report.mismatches)
        detected = sorted(flagged & set(victims))
        false_alarms = sorted(flagged - set(victims))

    out = ROOT / "eval" / "audit_results.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["records_written", "records_tampered", "tampered_ids",
                    "detected", "missed", "untouched", "false_alarms"])
        w.writerow([TOTAL, TAMPERED, " ".join(map(str, victims)),
                    len(detected), TAMPERED - len(detected),
                    TOTAL - TAMPERED, len(false_alarms)])
    print(f"Tampered {victims}")
    print(f"Detected {len(detected)} of {TAMPERED}; false alarms {len(false_alarms)} of {TOTAL - TAMPERED}")
    print(f"Wrote {out}")
    return {"detected": len(detected), "false_alarms": len(false_alarms)}


if __name__ == "__main__":
    main()