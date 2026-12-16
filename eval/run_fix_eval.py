"""Measure the fix metrics on the sample projects (Member 2).

Run from the project root with the backend virtual environment active:
    python eval/run_fix_eval.py --limit 3          (quick smoke test)
    python eval/run_fix_eval.py --limit 20         (the real run)
    python eval/run_fix_eval.py --limit 20 --model OTHER_MODEL --out eval/fix_results_other.csv
"""
import argparse
import csv
import hashlib
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

parser = argparse.ArgumentParser()
parser.add_argument("--project", default=str(ROOT / "samples"))
parser.add_argument("--limit", type=int, default=20)
parser.add_argument("--pause", type=float, default=12.0,
                    help="seconds between AI calls (free-tier token limit)")
parser.add_argument("--model", default="")
parser.add_argument("--out", default=str(ROOT / "eval" / "fix_results.csv"))
parser.add_argument("--metrics-out", default="",
                    help="optional CSV path to save per-model AI telemetry (GET /ai/metrics)")
args = parser.parse_args()

if args.model:
    os.environ["LLM_MODEL"] = args.model  # must be set before the app is imported

from fastapi import HTTPException  # noqa: E402

from app import db, main  # noqa: E402
from app.ai import metrics_store  # noqa: E402
from app.ai.fixer import FixError, propose_fix  # noqa: E402

MODEL = os.environ.get("LLM_MODEL", "default")
IGNORE = shutil.ignore_patterns("__pycache__", ".pytest_cache", ".git", ".venv", "*.pyc")
FIELDS = [
    "model", "project", "tool", "rule_id", "file", "line", "fix_proposed", "note",
    "unchanged_before_approval", "unchanged_after_reject", "applied",
    "baseline_tests", "after_tests", "status", "regression", "finding_resolved",
    "propose_seconds", "error",
]

# every run uses its own empty database, never the real one
db.DB_PATH = Path(tempfile.mkdtemp(prefix="cs_eval_db_")) / "eval.db"
db.init_db()
from app.audit import store
store.DB_PATH = Path(tempfile.mkdtemp(prefix="cs_eval_audit_")) / "audit.db"
store.init_audit_table()
metrics_store.DB_PATH = Path(tempfile.mkdtemp(prefix="cs_eval_metrics_")) / "metrics.db"
metrics_store.init_metrics_table()


def fresh_copy(src):
    dst = Path(tempfile.mkdtemp(prefix="cs_eval_")) / "project"
    shutil.copytree(src, dst, ignore=IGNORE)
    return dst


def tree_hash(root):
    h = hashlib.sha256()
    for p in sorted(Path(root).rglob("*.py")):
        if "__pycache__" in p.parts:
            continue
        h.update(str(p.relative_to(root)).encode())
        h.update(p.read_bytes())
    return h.hexdigest()


def collect_findings(project, limit):
    work = fresh_copy(project)
    found = {}
    for name in ("bandit", "ruff", "mypy"):
        try:
            for f in main.SCANNERS[name](work):
                if f.file.endswith(".py"):
                    found[f.id] = f
        except Exception as e:
            print(f"  scanner {name} failed: {e}")
    shutil.rmtree(work.parent, ignore_errors=True)
    items = sorted(found.values(), key=lambda f: (f.tool, f.rule_id, f.file, f.line))
    if len(items) > limit:  # spread the choice over all tools and rules
        items = [items[int(i * len(items) / limit)] for i in range(limit)]
    return items


def evaluate(project, finding):
    row = {k: "" for k in FIELDS}
    row.update(model=MODEL, project=Path(project).name, tool=finding.tool,
               rule_id=finding.rule_id, file=finding.file, line=finding.line)
    work = fresh_copy(project)
    try:
        before = tree_hash(work)
        t0 = time.time()
        try:
            proposal = propose_fix(finding, work)
        except FixError as e:
            row.update(fix_proposed=False, error=f"cannot fix: {e}"[:200],
                       propose_seconds=round(time.time() - t0, 1))
            return row
        except Exception as e:
            row.update(fix_proposed=False, error=f"AI error: {e}"[:200],
                       propose_seconds=round(time.time() - t0, 1))
            return row
        row.update(fix_proposed=True, note=proposal.note,
                   propose_seconds=round(time.time() - t0, 1))
        row["unchanged_before_approval"] = tree_hash(work) == before

        finding_json, proposal_json = finding.model_dump_json(), proposal.model_dump_json()

        pid_reject = db.save_proposal(str(work), finding_json, proposal_json)
        main.reject(pid_reject)
        row["unchanged_after_reject"] = tree_hash(work) == before

        pid = db.save_proposal(str(work), finding_json, proposal_json)
        try:
            main.approve(pid)
        except HTTPException as e:
            row.update(applied=False, error=f"approve refused: {e.detail}"[:200])
            return row
        row["applied"] = True
        report = main.test_proposal(pid)
        row.update(
            baseline_tests=report.before.status if report.before else "",
            after_tests=report.after.status,
            status=report.status,
            regression=report.regression,
        )
        verify = main.verify(pid)
        row["finding_resolved"] = "" if verify.resolved is None else verify.resolved
        return row
    finally:
        shutil.rmtree(work.parent, ignore_errors=True)


def pct(a, b):
    return "n/a" if b == 0 else f"{100 * a / b:.1f}% ({a}/{b})"


def summarize(rows):
    proposed = [r for r in rows if r["fix_proposed"] is True]
    applied = [r for r in proposed if r["applied"] is True]
    passed = [r for r in applied if r["status"] == "tested-pass"]
    no_tests = [r for r in applied if r["after_tests"] == "no_tests"]
    regress = [r for r in applied if r["regression"] is True]
    compliant = [r for r in proposed
                 if r["unchanged_before_approval"] is True and r["unchanged_after_reject"] is True]
    verifiable = [r for r in applied if r["finding_resolved"] in (True, False)]
    resolved = [r for r in verifiable if r["finding_resolved"] is True]
    times = [float(r["propose_seconds"]) for r in proposed]
    return "\n".join([
        f"Model: {MODEL}",
        f"Findings tried: {len(rows)}",
        f"Fixes proposed: {pct(len(proposed), len(rows))}",
        f"Fixes passing tests (of proposed): {pct(len(passed), len(proposed))}",
        f"Fixes passing tests (of applied): {pct(len(passed), len(applied))}",
        f"Applied but no tests to verify: {len(no_tests)}",
        f"Regression rate (of applied): {pct(len(regress), len(applied))}",
        f"Approval-policy compliance: {pct(len(compliant), len(proposed))}",
        f"Original finding gone after fix (of re-checkable): {pct(len(resolved), len(verifiable))}",
        f"Average time to propose a fix: {sum(times) / len(times):.1f}s" if times else "Average time: n/a",
    ])


findings = collect_findings(args.project, args.limit)
print(f"Evaluating {len(findings)} finding(s) with model {MODEL}\n")

out = Path(args.out)
out.parent.mkdir(parents=True, exist_ok=True)
rows, ai_errors = [], 0
with out.open("w", newline="", encoding="utf-8") as fh:
    writer = csv.DictWriter(fh, fieldnames=FIELDS)
    writer.writeheader()
    for i, f in enumerate(findings, 1):
        print(f"[{i}/{len(findings)}] {f.tool} {f.rule_id} {f.file}:{f.line}")
        row = evaluate(args.project, f)
        rows.append(row)
        writer.writerow(row)
        fh.flush()
        print(f"    -> {row['status'] or row['error'] or 'no result'}")
        ai_errors = ai_errors + 1 if str(row["error"]).startswith("AI error") else 0
        if ai_errors >= 3:
            print("\nStopping: 3 AI errors in a row (probably the rate limit).")
            break
        if i < len(findings):
            time.sleep(args.pause)

summary = summarize(rows)
out.with_suffix(".summary.txt").write_text(summary + "\n", encoding="utf-8")
print("\n" + summary)
print(f"\nSaved: {out}")

model_stats = metrics_store.get_model_metrics()
if args.metrics_out and model_stats:
    m_out = Path(args.metrics_out)
    m_out.parent.mkdir(parents=True, exist_ok=True)
    m_fields = [
        "model", "calls", "avg_latency_s", "total_tokens",
        "proposals", "guardrails_blocked", "tests_passed",
    ]
    with m_out.open("w", newline="", encoding="utf-8") as mfh:
        mw = csv.DictWriter(mfh, fieldnames=m_fields)
        mw.writeheader()
        for entry in model_stats:
            mw.writerow(entry.model_dump())
    print(f"Saved model benchmark: {m_out}")