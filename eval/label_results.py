"""Turn Member 3's raw_scan.csv / raw_timing.csv into the labelled CSVs and the metrics.

Run from the repo root:   backend\\.venv\\Scripts\\python.exe eval\\label_results.py
Reads:   eval/raw_scan.csv, eval/raw_timing.csv, and optionally eval/label_overrides.csv
Writes:  eval/bug_results.csv, eval/security_results.csv, eval/analysis_time.csv,
         eval/metrics_summary.md

The label comes from the runner's suggested_label (TP, FP or FN). To change one after
review, add a line "project,finding,label" to eval/label_overrides.csv (finding is the
finding id, or the key id such as K01 for a missed row). Labels: TP, FP, FN, DUP.
Rows with no label (projects without an answer key) are written as REVIEW and not counted.
An AI-review row that matches a key row already counted is labelled DUP
(the same problem reported twice) and is not counted either way.

precision = TP findings / (TP + FP findings), per category
recall    = distinct key rows found / all key rows, per category
false-positive rate = FP findings / all scored findings
Two views are reported: scanners only, and scanners plus AI review.
"""
import csv
from collections import defaultdict
from pathlib import Path

EVAL = Path(__file__).resolve().parent
LABELS = {"TP", "FP", "FN"}
AI = "ai-review"


def read_csv(path):
    with path.open(newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def write_csv(path, fields, rows):
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def pct(num, den):
    return "n/a" if den == 0 else f"{100 * num / den:.1f}%"


def main():
    raw = read_csv(EVAL / "raw_scan.csv")
    timing = read_csv(EVAL / "raw_timing.csv")
    overrides = {}
    override_file = EVAL / "label_overrides.csv"
    if override_file.exists():
        overrides = {
            (r["project"], r["finding"]): r["label"].strip().upper()
            for r in read_csv(override_file)
        }

    for r in raw:
        label = overrides.get((r["project"], r["finding"]), r["suggested_label"])
        label = label.strip().upper()
        r["label"] = label if label in LABELS | {"DUP"} else "REVIEW"

    found_by_tools = {
        (r["project"], r["key_id"]) for r in raw
        if r["label"] == "TP" and r["key_id"] and r["tool"] != AI
    }
    seen_ai = set()
    for r in raw:
        if r["label"] == "TP" and r["tool"] == AI and (r["project"], r["finding"]) not in overrides:
            k = (r["project"], r["key_id"])
            if k in found_by_tools or k in seen_ai:
                r["label"] = "DUP"
            seen_ai.add(k)

    fields = list(raw[0].keys())
    for cat, name in (("bug", "bug_results.csv"), ("security", "security_results.csv")):
        write_csv(EVAL / name, fields, [r for r in raw if r["category"] == cat])

    def numbers(cat, with_ai):
        scored = [r for r in raw if r["category"] == cat and r["label"] in LABELS]
        key_ids = {r["key_id"] for r in scored if r["key_id"]}
        use = [r for r in scored if with_ai or r["tool"] != AI]
        tp = sum(r["label"] == "TP" for r in use)
        fp = sum(r["label"] == "FP" for r in use)
        found = {r["key_id"] for r in use if r["label"] == "TP" and r["key_id"]}
        return {"tp": tp, "fp": fp, "found": len(found), "rows": len(key_ids)}

    view = {}
    for with_ai in (False, True):
        bug, sec = numbers("bug", with_ai), numbers("security", with_ai)
        view[with_ai] = (bug, sec, bug["fp"] + sec["fp"], bug["tp"] + sec["tp"] + bug["fp"] + sec["fp"])

    def cell(with_ai, which):
        bug, sec, fp, total = view[with_ai]
        return {
            "bp": pct(bug["tp"], bug["tp"] + bug["fp"]),
            "br": pct(bug["found"], bug["rows"]),
            "sp": pct(sec["tp"], sec["tp"] + sec["fp"]),
            "sr": pct(sec["found"], sec["rows"]),
            "fr": pct(fp, total),
        }[which]

    by_project = defaultdict(list)
    for t in timing:
        by_project[t["project"]].append(t)
    time_rows = []
    for project, runs in by_project.items():
        seconds = [float(t["seconds"]) for t in runs]
        time_rows.append({
            "project": project, "python_files": runs[0]["python_files"],
            "runs": len(runs), "avg_seconds": f"{sum(seconds) / len(seconds):.2f}",
            "min_seconds": f"{min(seconds):.2f}", "max_seconds": f"{max(seconds):.2f}",
            "findings": runs[0]["findings"],
        })
    write_csv(EVAL / "analysis_time.csv",
              ["project", "python_files", "runs", "avg_seconds", "min_seconds",
               "max_seconds", "findings"], time_rows)

    ai_rows = [r for r in raw if r["tool"] == AI]
    ai_tp = sum(r["label"] == "TP" for r in ai_rows)
    ai_fp = sum(r["label"] == "FP" for r in ai_rows)
    ai_dup = sum(r["label"] == "DUP" for r in ai_rows)
    ai_unscored = sum(r["label"] == "REVIEW" for r in ai_rows)
    review = sum(r["label"] == "REVIEW" for r in raw)
    lines = [
        "| Metric | Scanners only | Scanners + AI review |",
        "|---|---|---|",
        f"| Bug precision | {cell(False, 'bp')} | {cell(True, 'bp')} |",
        f"| Bug recall | {cell(False, 'br')} | {cell(True, 'br')} |",
        f"| Security precision | {cell(False, 'sp')} | {cell(True, 'sp')} |",
        f"| Security recall | {cell(False, 'sr')} | {cell(True, 'sr')} |",
        f"| False-positive rate | {cell(False, 'fr')} | {cell(True, 'fr')} |",
        "",
        f"AI review rows: {len(ai_rows)} ({ai_tp} new true positives, {ai_fp} false positives, "
        f"{ai_dup} duplicates of a problem already counted, {ai_unscored} on projects without an answer key).",
        "",
        "Analysis time per project (scanners only):",
        "",
        "| Project | Python files | Runs | Avg s | Min s | Max s | Findings |",
        "|---|---|---|---|---|---|---|",
        *[f"| {t['project']} | {t['python_files']} | {t['runs']} | {t['avg_seconds']} | {t['min_seconds']} | {t['max_seconds']} | {t['findings']} |" for t in time_rows],
    ]
    if review:
        lines += ["", f"{review} row(s) are marked REVIEW (no answer key) and are not counted."]
    text = "\n".join(lines)
    (EVAL / "metrics_summary.md").write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()