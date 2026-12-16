"""K6 evaluation (Member 3): time a shallow clone + scan of two real public repos.
Needs internet and git. Run from the repo root:   python eval/github_scan_bench.py
Output: eval/github_scan_bench.csv   (temp folders are deleted after each run)
"""
import csv
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app import repo_loader  # noqa: E402
from app.main import ScanRequest, scan_project  # noqa: E402

REPOS = ["https://github.com/pallets/itsdangerous", "https://github.com/pallets/click"]


def main() -> None:
    rows = []
    for url in REPOS:
        t0 = time.perf_counter()
        folder, sha = repo_loader.clone_temp_repo(url)
        clone_s = time.perf_counter() - t0
        try:
            t1 = time.perf_counter()
            scan = scan_project(ScanRequest(project_path=str(folder)))
            scan_s = time.perf_counter() - t1
            rows.append({"repo": url, "commit": sha, "clone_s": round(clone_s, 1),
                         "scan_s": round(scan_s, 1), "total_s": round(clone_s + scan_s, 1),
                         "files": scan.files_scanned, "findings": len(scan.findings),
                         "grade": scan.grade})
        finally:
            repo_loader.cleanup_temp_repo(folder)
        print(rows[-1], "| folder deleted:", not folder.exists())
    out = ROOT / "eval" / "github_scan_bench.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print("wrote", out)


if __name__ == "__main__":
    main()