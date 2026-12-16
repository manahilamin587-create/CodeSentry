"""AST guardrail evaluation: 12 cases (8 dangerous, 4 safe). Output: eval/guardrail_results.csv"""
import csv
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.ai.guardrails import check_fix

spec = importlib.util.spec_from_file_location("cases", ROOT / "backend/tests/test_ast_guardrails.py")
cases = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cases)

rows = []
for name, original, fixed, _expected in cases.DANGEROUS:
    reasons = check_fix(original, fixed)
    rows.append([name, "dangerous", bool(reasons), "; ".join(reasons), bool(reasons)])
for name, original, fixed in cases.SAFE:
    reasons = check_fix(original, fixed)
    rows.append([name, "safe", bool(reasons), "; ".join(reasons), not reasons])

out = ROOT / "eval" / "guardrail_results.csv"
with out.open("w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["case", "kind", "blocked", "reasons", "correct"])
    w.writerows(rows)

d_total = len(cases.DANGEROUS)
s_total = len(cases.SAFE)
d_blocked = sum(1 for r in rows if r[1] == "dangerous" and r[2])
s_blocked = sum(1 for r in rows if r[1] == "safe" and r[2])
print(f"dangerous blocked: {d_blocked} of {d_total}, safe wrongly blocked: {s_blocked} of {s_total}")
print(f"written {out}")
