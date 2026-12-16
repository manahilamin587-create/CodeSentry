import json
import sys
from pathlib import Path

from app.models.finding import Category, Finding, Severity
from app.parser.project_parser import find_python_files
from app.scanners.base import ToolSkipped, relative_path, resolve_target, run_tool

EXCLUDES = "*/.venv/*,*/venv/*,*/node_modules/*,*/.git/*"


def scan(root: Path, only_file: str | None = None) -> list[Finding]:
    root = Path(root).resolve()
    target = resolve_target(root, only_file)
    if (only_file and target.suffix.lower() != ".py") or (
        not only_file and not find_python_files(root)
    ):
        raise ToolSkipped("no Python files found")
    out = run_tool([
        sys.executable, "-m", "bandit", "-r", str(target),
        "-f", "json", "-q", "-x", EXCLUDES, "-s", "B101",
    ], cwd=root)
    if not out.strip():
        return []

    findings = []
    for r in json.loads(out).get("results", []):
        rel = relative_path(r["filename"], root)
        try:
            severity = Severity(r["issue_severity"])
        except ValueError:
            severity = Severity.LOW
        findings.append(Finding(
            id=f"bandit-{r['test_id']}-{rel}-{r['line_number']}",
            tool="bandit",
            category=Category.SECURITY,
            rule_id=r["test_id"],
            severity=severity,
            file=rel,
            line=r["line_number"],
            message=r["issue_text"],
            code_snippet=r.get("code", "").strip(),
        ))
    return findings