import json
import re
import shutil
import subprocess
from pathlib import Path

from app.models.finding import Category, Finding, Severity
from app.parser.project_parser import JS_EXTENSIONS, find_js_files
from app.scanners.base import ToolSkipped, get_line, relative_path, resolve_target

_BUILTIN_JS_RULES: list[tuple[str, re.Pattern[str], Severity, Category, str]] = [
    (
        "no-eval",
        re.compile(r"\beval\s*\("),
        Severity.HIGH,
        Category.SECURITY,
        "eval() executes arbitrary JavaScript strings and enables code injection.",
    ),
    (
        "no-implied-eval",
        re.compile(r"\b(?:setTimeout|setInterval)\s*\(\s*[\"']"),
        Severity.HIGH,
        Category.SECURITY,
        "Passing a string to setTimeout/setInterval behaves like eval().",
    ),
    (
        "no-new-func",
        re.compile(r"\bnew\s+Function\s*\("),
        Severity.HIGH,
        Category.SECURITY,
        "new Function() compiles dynamic strings like eval().",
    ),
    (
        "no-unsanitized-innerhtml",
        re.compile(r"\.innerHTML\s*="),
        Severity.MEDIUM,
        Category.SECURITY,
        "Direct innerHTML assignment can introduce cross-site scripting (XSS).",
    ),
    (
        "no-debugger",
        re.compile(r"\bdebugger\s*;?"),
        Severity.LOW,
        Category.BUG,
        "Remove leftover debugger statement before shipping.",
    ),
]


def _parse_eslint_json(stdout: str, root: Path) -> list[Finding]:
    """Convert ESLint JSON output into shared Finding objects."""
    if not stdout.strip():
        return []
    findings: list[Finding] = []
    for file_entry in json.loads(stdout):
        rel = relative_path(file_entry.get("filePath", ""), root)
        for msg in file_entry.get("messages", []):
            rule_id = msg.get("ruleId") or "eslint"
            line = int(msg.get("line") or 1)
            sev_num = msg.get("severity", 1)
            is_sec = any(
                k in rule_id for k in ("eval", "func", "script", "xss", "security", "html")
            )
            severity = (
                Severity.HIGH
                if (sev_num == 2 and is_sec)
                else Severity.MEDIUM
                if sev_num == 2
                else Severity.LOW
            )
            findings.append(
                Finding(
                    id=f"eslint-{rule_id}-{rel}-{line}",
                    tool="eslint",
                    category=Category.SECURITY if is_sec else Category.BUG,
                    rule_id=rule_id,
                    severity=severity,
                    file=rel,
                    line=line,
                    message=msg.get("message", "ESLint issue"),
                    code_snippet=get_line(root, rel, line),
                )
            )
    return findings


def _scan_builtin(root: Path, files: list[Path]) -> list[Finding]:
    findings: list[Finding] = []
    for file_path in files:
        try:
            text = file_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        rel = relative_path(str(file_path), root)
        for line_no, line in enumerate(text.splitlines(), start=1):
            stripped = line.strip()
            if stripped.startswith("//") or stripped.startswith("/*"):
                continue
            for rule_id, pattern, severity, category, message in _BUILTIN_JS_RULES:
                if pattern.search(line):
                    findings.append(
                        Finding(
                            id=f"eslint-{rule_id}-{rel}-{line_no}",
                            tool="eslint",
                            category=category,
                            rule_id=rule_id,
                            severity=severity,
                            file=rel,
                            line=line_no,
                            message=message,
                            code_snippet=get_line(root, rel, line_no),
                        )
                    )
                    break
    return findings


def _has_eslint_config(root: Path) -> bool:
    names = (
        "eslint.config.js",
        "eslint.config.mjs",
        ".eslintrc",
        ".eslintrc.json",
        ".eslintrc.js",
        ".eslintrc.yml",
    )
    return any((root / name).exists() for name in names)


def scan(root: Path, only_file: str | None = None) -> list[Finding]:
    """Scan JavaScript/TypeScript files using ESLint (when configured) or built-in JS rules."""
    root = Path(root).resolve()
    target = resolve_target(root, only_file)

    if only_file:
        if target.suffix.lower() not in JS_EXTENSIONS:
            raise ToolSkipped("not a JS/TS file")
        files = [target]
    else:
        files = find_js_files(root)
        if not files:
            raise ToolSkipped("no JS/TS files found")

    eslint_bin = shutil.which("eslint")
    if eslint_bin and _has_eslint_config(root):
        try:
            proc = subprocess.run(
                [eslint_bin, str(target), "-f", "json"],
                cwd=root,
                capture_output=True,
                text=True,
                timeout=60,
                encoding="utf-8",
                errors="replace",
            )
            if proc.returncode in (0, 1) and proc.stdout.strip():
                return _parse_eslint_json(proc.stdout, root)
        except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
            pass

    return _scan_builtin(root, files)
