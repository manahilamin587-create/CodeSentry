"""K7 evaluation (Member 3): is the exported SARIF well-formed, and does it leak secrets?

Checks, on samples/sample_app1 and samples/sample_secrets:
  root keys ($schema, version 2.1.0, runs), driver name, level in {error, warning, note},
  startLine >= 1, ruleId/message present, and 0 raw secret values in the whole JSON.
Run from the repo root:   python eval/sarif_validation.py
Output: eval/sarif_validation.csv
"""
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.main import ScanRequest, scan_project  # noqa: E402
from app.sarif import findings_to_sarif  # noqa: E402

SECRET_LINE = re.compile(r"""(?i)(key|secret|token|password|passwd)\w*\s*[:=]\s*["']([^"']{8,})["']""")
SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__"}


def raw_secrets(folder: Path) -> set[str]:
    found = set()
    for p in folder.rglob("*"):
        if p.is_file() and not (set(p.parts) & SKIP_DIRS):
            try:
                text = p.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            found.update(m.group(2) for m in SECRET_LINE.finditer(text))
    return found


def problems(doc: dict) -> list[str]:
    bad = []
    for key in ("$schema", "version", "runs"):
        if key not in doc:
            bad.append(f"missing {key}")
    if doc.get("version") != "2.1.0":
        bad.append("version is not 2.1.0")
    run = (doc.get("runs") or [{}])[0]
    if run.get("tool", {}).get("driver", {}).get("name") != "CodeSentry":
        bad.append("driver name")
    for r in run.get("results", []):
        if r.get("level") not in {"error", "warning", "note"}:
            bad.append(f"bad level {r.get('level')}")
        if not r.get("ruleId") or not r.get("message", {}).get("text"):
            bad.append("missing ruleId or message")
        loc = r["locations"][0]["physicalLocation"]
        if loc["region"]["startLine"] < 1:
            bad.append("startLine < 1")
    return bad


def main() -> None:
    rows = []
    for name in ("sample_app1", "sample_secrets"):
        folder = ROOT / "samples" / name
        scan = scan_project(ScanRequest(project_path=str(folder)))
        doc = findings_to_sarif(str(folder), list(scan.findings))
        text = json.dumps(doc)
        leaked = [s for s in raw_secrets(folder) if s in text]
        bad = problems(doc)
        rows.append({
            "sample": name, "findings": len(scan.findings),
            "results_in_sarif": len(doc["runs"][0]["results"]),
            "rules": len(doc["runs"][0]["tool"]["driver"]["rules"]),
            "structure_problems": len(bad), "raw_secrets_leaked": len(leaked),
            "valid": "yes" if not bad and not leaked else "NO",
        })
    out = ROOT / "eval" / "sarif_validation.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(r)
    print("wrote", out)


if __name__ == "__main__":
    main()