import os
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
        sys.executable, "-m", "mypy", str(target),
        "--output", "json", "--ignore-missing-imports", "--explicit-package-bases",
        "--no-error-summary", "--cache-dir", os.devnull,
        "--exclude", r"(^|/)(\.?venv|node_modules|\.git)/",
    ], cwd=root)

    findings = []
    for raw in out.splitlines():
        try:
            r = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if r.get("severity") != "error":
            continue
        rel = relative_path(r["file"], root)
        # mypy also reports errors in files the target imports: keep only the target
        if only_file and rel != relative_path(str(target), root):
            continue
        line = r["line"]
        code = r.get("code") or "mypy"
        message = r["message"]
        if r.get("hint"):
            message += f" ({r['hint']})"
        findings.append(Finding(
            id=f"mypy-{code}-{rel}-{line}",
            tool="mypy",
            category=Category.BUG,
            rule_id=code,
            severity=Severity.MEDIUM,
            file=rel,
            line=line,
            message=message,
            code_snippet=get_line(root, rel, line),
        ))
    return findings