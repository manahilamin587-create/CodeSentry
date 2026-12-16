"""Evaluate JS/TS second-language analysis (Member 1, K1) on samples/sample_js.

Writes eval/js_results.csv with each detected finding and whether OWASP A03 / CWE-95
was mapped accurately.
"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.main import ScanRequest, scan_project  # noqa: E402


def main() -> None:
    sample_js = ROOT / "samples" / "sample_js"
    res = scan_project(ScanRequest(project_path=str(sample_js)))

    rows = []
    for f in res.findings:
        rows.append(
            {
                "project": "sample_js",
                "finding": f.id,
                "tool": f.tool,
                "rule_id": f.rule_id,
                "severity": f.severity.value,
                "file": f.file,
                "line": f.line,
                "owasp": f.owasp,
                "cwe": f.cwe,
            }
        )

    out = ROOT / "eval" / "js_results.csv"
    with out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(
            fh,
            fieldnames=["project", "finding", "tool", "rule_id", "severity", "file", "line", "owasp", "cwe"],
        )
        w.writeheader()
        w.writerows(rows)

    print(f"sample_js: {len(rows)} finding(s), score {res.security_score} ({res.grade})")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
