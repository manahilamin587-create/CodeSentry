"""Evaluation runner 

One command that runs sample projects through the backend and writes RAW result files.
Member 1 labels raw_scan.csv into bug_results.csv / security_results.csv; Member 2's
numbers come from run_fix_eval.py. This runner never edits a sample: every fix step runs
on a temporary copy, and the samples are checked (and restored) at the end.

Run from the repo root with the backend venv active:

    python eval/run_eval.py                          scan every sample, 3 timed runs each
    python eval/run_eval.py --samples sample_clean   only one sample
    python eval/run_eval.py --ai-review              also run the AI review (uses the AI key)
    python eval/run_eval.py --fix 3                  also propose/approve/test/rollback 3 findings per project
    python eval/run_eval.py --outside "C:/path/to/project"   add the chosen outside project

Output (in eval/ unless --out-dir is given):
    raw_scan.csv      one row per finding, plus one row per missed key item
    raw_timing.csv    analysis time per project and run
    raw_pipeline.csv  only with --fix: seconds per step and the test result
"""
import argparse
import csv
import hashlib
import re
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "samples"
KEY_FILE = SAMPLES / "known_bugs.md"
sys.path.insert(0, str(ROOT / "backend"))

# The agreed columns (see eval/README.md). Extra columns always come after them.
COMMON = ["project", "finding", "tool", "expected", "found", "time", "test_result"]
SCAN_FIELDS = COMMON + [
    "key_id", "category", "rule_id", "file", "line", "severity", "suggested_label",
]
TIMING_FIELDS = ["project", "python_files", "run", "seconds", "findings"]
PIPELINE_FIELDS = COMMON + [
    "key_id", "rule_id", "file", "line",
    "propose_s", "approve_s", "test_s", "rollback_s", "status", "error",
]
TEST_RESULT = {"passed": "pass", "failed": "fail", "no_tests": "no-tests"}
IGNORE = shutil.ignore_patterns("__pycache__", ".pytest_cache", ".git", ".venv", "*.pyc")


class RunnerError(Exception):
    pass


# --------------------------------------------------------------------------- answer key

@dataclass
class KeyRow:
    id: str
    project: str
    rel_file: str
    start: int
    end: int
    type: str
    severity: str
    problem: str


KEY_ROW = re.compile(
    r"^\|\s*([A-Za-z]\d+)\s*\|\s*([^|]+?)\s*\|\s*(\d+)(?:-(\d+))?\s*\|"
    r"\s*(bug|security)\s*\|\s*(LOW|MEDIUM|HIGH)\s*\|\s*(.*?)\s*\|\s*$"
)


def load_key(path: Path = KEY_FILE) -> list[KeyRow]:
    """Read the answer-key table(s) from samples/known_bugs.md."""
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        m = KEY_ROW.match(line)
        if not m:
            continue
        key_id, file, start, end, typ, sev, problem = m.groups()
        project, _, rel = file.replace("\\", "/").partition("/")
        rows.append(KeyRow(key_id, project, rel, int(start), int(end or start), typ, sev, problem))
    return rows


def matches(key: KeyRow, project: str, finding) -> bool:
    """Same file, line within 1 of the key's line (or range), same type."""
    category = getattr(finding.category, "value", finding.category)
    return (
        key.project == project
        and key.rel_file == finding.file.replace("\\", "/")
        and key.start - 1 <= finding.line <= key.end + 1
        and key.type == category
    )


def best_key(keys: list[KeyRow], project: str, finding, used: set[str]) -> KeyRow | None:
    """The key row a finding belongs to: an unused row first, then the nearest line."""
    candidates = [k for k in keys if matches(k, project, finding)]
    if not candidates:
        return None

    def distance(k: KeyRow) -> int:
        if k.start <= finding.line <= k.end:
            return 0
        return min(abs(finding.line - k.start), abs(finding.line - k.end))

    return min(candidates, key=lambda k: (k.id in used, distance(k)))


# --------------------------------------------------------------------------- safety

CACHE_DIRS = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".git"}


def tree_hash(root: Path) -> str:
    """Fingerprint of the real files; scanner caches are not part of a sample."""
    h = hashlib.sha256()
    for p in sorted(Path(root).rglob("*")):
        if p.is_file() and not CACHE_DIRS & set(p.relative_to(root).parts):
            h.update(str(p.relative_to(root)).encode())
            h.update(p.read_bytes())
    return h.hexdigest()


def restore_samples() -> None:
    subprocess.run(["git", "checkout", "--", "samples"], cwd=ROOT, check=False)


def check_allowed(path: Path, outside: list[Path]) -> Path:
    """Only a project inside samples/ or the explicitly chosen outside project may run."""
    p = path.resolve()
    if p in [o.resolve() for o in outside]:
        if ROOT.resolve() in p.parents or p == ROOT.resolve():
            raise RunnerError(f"{p} is inside the CodeSentry repo; it is not an outside project.")
    elif SAMPLES.resolve() not in p.parents:
        raise RunnerError(
            f"Refusing to run on {p}: it is not a folder inside samples/ "
            "and was not given with --outside."
        )
    if not p.is_dir():
        raise RunnerError(f"Not a folder: {p}")
    if not any(p.rglob("*.py")):
        raise RunnerError(f"No Python files in {p}")
    return p


def pick_projects(names: list[str] | None, outside: list[Path]) -> list[Path]:
    if names:
        found = [SAMPLES / n for n in names]
    else:
        found = sorted(
            d for d in SAMPLES.iterdir()
            if d.is_dir()
            and not d.name.startswith(".")
            and d.name != "sample_inject"
            and any(d.rglob("*.py"))
        )
    return [check_allowed(p, outside) for p in found] + [check_allowed(o, outside) for o in outside]


def fresh_copy(src: Path) -> Path:
    dst = Path(tempfile.mkdtemp(prefix="cs_runeval_")) / "project"
    shutil.copytree(src, dst, ignore=IGNORE)
    return dst


# --------------------------------------------------------------------------- steps

def scan_project(app_main, project: Path):
    t0 = time.perf_counter()
    res = app_main.scan_project(app_main.ScanRequest(project_path=str(project)))
    return res, time.perf_counter() - t0


def run_ai_review(app_main, project: Path, res, pause: float):
    """AI review file by file. Returns (new findings, seconds, notes)."""
    from fastapi import HTTPException

    files = [f.path for f in res.project.files if f.path.endswith(".py")]
    known, added, notes = list(res.findings), [], []
    t0 = time.perf_counter()
    for i, file in enumerate(files):
        try:
            found = app_main.ai_review(app_main.ReviewRequest(
                project_path=str(project), file=file, known_findings=known))
        except HTTPException as e:
            notes.append(f"{file}: {e.detail}")
            if "rate limit" in str(e.detail).lower():
                break
        except Exception as e:  # keep going, record why
            notes.append(f"{file}: {e}")
        else:
            seen = {k.id for k in known}
            new = [f for f in found if f.id not in seen]
            known += new
            added += new
        if i < len(files) - 1:
            time.sleep(pause)
    return added, time.perf_counter() - t0, notes


def scan_rows(project: str, findings, secs: float, key: list[KeyRow], has_key: bool):
    """One row per finding; one extra row per key item nobody found (a miss)."""
    mine = [k for k in key if k.project == project]
    hit_ids, rows = set(), []
    for f in findings:
        hit = best_key(mine, project, f, hit_ids)
        if hit:
            hit_ids.add(hit.id)
        rows.append({
            "project": project, "finding": f.id, "tool": f.tool,
            "expected": ("yes" if hit else "no") if has_key else "",
            "found": "yes", "time": round(secs, 3), "test_result": "not-run",
            "key_id": hit.id if hit else "",
            "category": getattr(f.category, "value", f.category),
            "rule_id": f.rule_id, "file": f.file, "line": f.line,
            "severity": getattr(f.severity, "value", f.severity),
            "suggested_label": ("TP" if hit else "FP") if has_key else "",
        })
    if has_key:
        for k in mine:
            if k.id not in hit_ids:
                rows.append({
                    "project": project, "finding": k.id, "tool": "", "expected": "yes",
                    "found": "no", "time": round(secs, 3), "test_result": "not-run",
                    "key_id": k.id, "category": k.type, "rule_id": "",
                    "file": k.rel_file, "line": k.start, "severity": k.severity,
                    "suggested_label": "FN",
                })
    return rows


def pipeline_row(app_main, project: Path, finding, key_row: KeyRow | None, has_key: bool):
    """propose -> approve -> test -> rollback on a temporary copy of the project."""
    from fastapi import HTTPException

    row = {k: "" for k in PIPELINE_FIELDS}
    row.update(
        project=project.name, finding=finding.id, tool=finding.tool,
        expected=("yes" if key_row else "no") if has_key else "", found="yes",
        key_id=key_row.id if key_row else "", rule_id=finding.rule_id,
        file=finding.file, line=finding.line, test_result="not-run",
    )
    work = fresh_copy(project)
    total0 = time.perf_counter()
    try:
        def step(name, fn):
            t0 = time.perf_counter()
            try:
                return fn()
            finally:
                row[name] = round(time.perf_counter() - t0, 3)

        try:
            record = step("propose_s", lambda: app_main.propose(
                app_main.ExplainRequest(project_path=str(work), finding=finding)))
        except HTTPException as e:
            row["error"] = f"propose refused: {e.detail}"[:200]
            return row
        try:
            step("approve_s", lambda: app_main.approve(record.id))
        except HTTPException as e:
            row["error"] = f"approve refused: {e.detail}"[:200]
            return row
        report = step("test_s", lambda: app_main.test_proposal(record.id))
        row["test_result"] = TEST_RESULT.get(report.after.status, "error")
        row["status"] = report.status
        try:
            step("rollback_s", lambda: app_main.rollback(record.id))
        except HTTPException as e:
            row["error"] = f"rollback refused: {e.detail}"[:200]
        return row
    except Exception as e:  # AI error, rate limit, ...
        row["error"] = f"{type(e).__name__}: {e}"[:200]
        return row
    finally:
        row["time"] = round(time.perf_counter() - total0, 3)
        shutil.rmtree(work.parent, ignore_errors=True)


def spread(items: list, n: int) -> list:
    if n <= 0:
        return []
    if len(items) <= n:
        return items
    return [items[int(i * len(items) / n)] for i in range(n)]


# --------------------------------------------------------------------------- main

def write_csv(path: Path, fields: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def main(argv: list[str] | None = None) -> dict:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--samples", nargs="*", help="sample folder names (default: all samples)")
    ap.add_argument("--outside", action="append", default=[], help="the chosen outside project")
    ap.add_argument("--runs", type=int, default=3, help="timed scans per project (default 3)")
    ap.add_argument("--ai-review", action="store_true", help="also run the AI review")
    ap.add_argument("--fix", type=int, default=0, metavar="N",
                    help="also run propose/approve/test/rollback on N findings per project")
    ap.add_argument("--pause", type=float, default=12.0, help="seconds between AI calls")
    ap.add_argument("--out-dir", default=str(ROOT / "eval"))
    args = ap.parse_args(argv)

    outside = [Path(p).expanduser() for p in args.outside]
    projects = pick_projects(args.samples, outside)
    if not projects:
        raise RunnerError("No projects to run.")

    before = tree_hash(SAMPLES)
    key = load_key()
    out_dir = Path(args.out_dir)

    from app import db, main as app_main  # noqa: E402  (heavy import, after the safety checks)

    if args.fix:
        # the fix steps write proposals and audit records: use throw-away databases
        from app.audit import store  # noqa: E402

        tmp = Path(tempfile.mkdtemp(prefix="cs_runeval_db_"))
        db.DB_PATH = tmp / "eval.db"
        db.init_db()
        store.DB_PATH = tmp / "audit.db"
        store.init_audit_table()

    scan_out, timing_out, pipe_out, notes = [], [], [], []
    for project in projects:
        name = project.name
        has_key = project.resolve().parent == SAMPLES.resolve() and any(k.project == name for k in key)
        print(f"== {name}")
        first, secs_list = None, []
        for run in range(1, args.runs + 1):
            res, secs = scan_project(app_main, project)
            first = first or (res, secs)
            secs_list.append(secs)
            timing_out.append({
                "project": name, "python_files": res.files_scanned, "run": run,
                "seconds": round(secs, 3), "findings": len(res.findings),
            })
        res, secs = first
        findings = list(res.findings)
        print(f"   {len(findings)} findings, {res.files_scanned} files, "
              f"average {sum(secs_list) / len(secs_list):.2f}s over {len(secs_list)} run(s)")

        if args.ai_review:
            added, ai_secs, ai_notes = run_ai_review(app_main, project, res, args.pause)
            findings += added
            notes += [f"{name}: {n}" for n in ai_notes]
            print(f"   AI review added {len(added)} finding(s) in {ai_secs:.1f}s"
                  + (f" ({len(ai_notes)} file(s) skipped)" if ai_notes else ""))

        scan_out += scan_rows(name, findings, secs, key, has_key)

        if args.fix:
            py = [f for f in findings if f.file.endswith(".py") and f.tool != "pip-audit"]
            for i, f in enumerate(spread(py, args.fix), 1):
                hit = best_key(key, name, f, set()) if has_key else None
                print(f"   [{i}] fix {f.tool} {f.rule_id} {f.file}:{f.line}")
                pipe_out.append(pipeline_row(app_main, project, f, hit, has_key))
                time.sleep(args.pause)

    paths = {"scan": out_dir / "raw_scan.csv", "timing": out_dir / "raw_timing.csv"}
    write_csv(paths["scan"], SCAN_FIELDS, scan_out)
    write_csv(paths["timing"], TIMING_FIELDS, timing_out)
    if args.fix:
        paths["pipeline"] = out_dir / "raw_pipeline.csv"
        write_csv(paths["pipeline"], PIPELINE_FIELDS, pipe_out)

    # the samples must be exactly as before; restore them if anything changed them
    restored = False
    if tree_hash(SAMPLES) != before:
        restore_samples()
        restored = True
        print("WARNING: samples were changed during the run and have been restored.")

    labelled = [r for r in scan_out if r["suggested_label"]]
    tp = sum(r["suggested_label"] == "TP" for r in labelled)
    fp = sum(r["suggested_label"] == "FP" for r in labelled)
    fn = sum(r["suggested_label"] == "FN" for r in labelled)
    print("\nSuggested labels (auto-matched against samples/known_bugs.md; Member 1 confirms):")
    print(f"   TP {tp}   FP {fp}   FN {fn}")
    for note in notes:
        print("   note:", note)
    for label, path in paths.items():
        print(f"Wrote {path}")
    return {"paths": paths, "scan_rows": scan_out, "tp": tp, "fp": fp, "fn": fn,
            "restored": restored, "notes": notes}


if __name__ == "__main__":
    try:
        main()
    except RunnerError as e:
        sys.exit(f"Refused: {e}")