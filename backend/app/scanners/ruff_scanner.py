import json
import sys
from pathlib import Path

from app.models.finding import Category, Finding, Severity
from app.parser.project_parser import find_python_files
from app.scanners.base import ToolSkipped, get_line, relative_path, resolve_target, run_tool


def scan(root: Path, only_file: str | None = None) -> list[Finding]:
    root = Path(root).resolve()
    target = resolve_target(root, only_file)
    if (only_file and target.suffix.lower() != ".py") or (
        not only_file and not find_python_files(root)
    ):
        raise ToolSkipped("no Python files found")
    out = run_tool([
        sys.executable, "-m", "ruff", "check", str(target),
        "--select", "F,E9", "--output-format", "json", "--no-cache",
    ], cwd=root)
    if not out.strip():
        return []

    findings = []
    for r in json.loads(out):
        rel = relative_path(r["filename"], root)
        line = r["location"]["row"]
        code = r["code"] or "SYNTAX"
        # Undefined names and syntax errors are more serious than unused imports
        severity = Severity.MEDIUM if code in ("F821", "E902") or code.startswith("E9") else Severity.LOW
        findings.append(Finding(
            id=f"ruff-{code}-{rel}-{line}",
            tool="ruff",
            category=Category.BUG,
            rule_id=code,
            severity=severity,
            file=rel,
            line=line,
            message=r["message"],
            code_snippet=get_line(root, rel, line),
        ))
    return findings