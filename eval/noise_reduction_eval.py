"""Evaluate test-folder noise reduction (Member 1, K3) when exclude_tests=True.

Compares exclude_tests=False vs exclude_tests=True on a multi-file Python project
with test fixtures (and on samples/sample_secrets) and writes eval/noise_reduction.csv.
"""
import csv
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.main import ScanRequest, scan_project  # noqa: E402


def main() -> None:
    tmp = Path(tempfile.mkdtemp(prefix="cs_noise_eval_"))
    try:
        proj = tmp / "sample_with_tests"
        (proj / "tests").mkdir(parents=True)
        (proj / "app.py").write_text(
            "def run(expr: str):\n    return eval(expr)\n",
            encoding="utf-8",
        )
        (proj / "tests" / "test_app.py").write_text(
            "import os\n"
            'TEST_TOKEN = "tok-test-1234567890"\n'
            "def test_ok(x):\n"
            "    return x\n",
            encoding="utf-8",
        )

        targets = [("sample_with_tests", proj), ("sample_secrets", ROOT / "samples" / "sample_secrets")]
        rows = []
        for label, path in targets:
            with_t = scan_project(ScanRequest(project_path=str(path), exclude_tests=False))
            no_t = scan_project(ScanRequest(project_path=str(path), exclude_tests=True))
            removed = len(with_t.findings) - len(no_t.findings)
            pct = (100.0 * removed / len(with_t.findings)) if with_t.findings else 0.0
            rows.append(
                {
                    "project": label,
                    "files_with_tests": with_t.files_scanned,
                    "files_without_tests": no_t.files_scanned,
                    "findings_with_tests": len(with_t.findings),
                    "findings_without_tests": len(no_t.findings),
                    "noise_removed": removed,
                    "reduction_pct": f"{pct:.1f}%",
                    "score_with_tests": with_t.security_score,
                    "score_without_tests": no_t.security_score,
                }
            )
            print(
                f"{label}: findings {len(with_t.findings)} -> {len(no_t.findings)} "
                f"(-{removed}, {pct:.1f}%), score {with_t.security_score} -> {no_t.security_score}"
            )

        out = ROOT / "eval" / "noise_reduction.csv"
        with out.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(
                fh,
                fieldnames=[
                    "project",
                    "files_with_tests",
                    "files_without_tests",
                    "findings_with_tests",
                    "findings_without_tests",
                    "noise_removed",
                    "reduction_pct",
                    "score_with_tests",
                    "score_without_tests",
                ],
            )
            w.writeheader()
            w.writerows(rows)
        print(f"Wrote {out}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
