from pathlib import Path

from app.models.finding import Category, Finding, Severity
from app.parser.project_parser import is_ignored_path, load_ignore_patterns
from app.scanners.base import get_line, relative_path, resolve_target
from app.scanners.secret_patterns import (
    HIGH_SEVERITY_PATTERNS,
    SECRET_PATTERNS,
    extract_secret,
)

SKIP_DIRS = {
    ".venv",
    "venv",
    "node_modules",
    ".git",
    "__pycache__",
    ".mypy_cache",
    ".ruff_cache",
    ".pytest_cache",
}
TEXT_EXTENSIONS = {
    ".py",
    ".js",
    ".jsx",
    ".ts",
    ".html",
    ".css",
    ".json",
    ".yml",
    ".yaml",
    ".txt",
    ".cfg",
    ".ini",
}
SCAN_EXTENSIONS = TEXT_EXTENSIONS
MAX_FILE_BYTES = 1_000_000


def mask_secret(value: str) -> str:
    """Keep at most the first 4 characters and mask the remainder."""
    if len(value) > 4:
        return value[:4] + "****"
    return "****"


def _is_scannable(
    path: Path, root: Path, ignore_patterns: list[str] | None = None
) -> bool:
    if not path.is_file():
        return False
    rel_parts = path.relative_to(root).parts
    if any(part in SKIP_DIRS for part in rel_parts):
        return False
    if is_ignored_path("/".join(rel_parts), ignore_patterns, exclude_tests=False):
        return False
    return path.suffix.lower() in TEXT_EXTENSIONS or path.name == ".env"


def _iter_files(root: Path, only_file: str | None) -> list[Path]:
    target = resolve_target(root, only_file)
    if target.is_file():
        return [target]
    patterns = load_ignore_patterns(root)
    return sorted(p for p in root.rglob("*") if _is_scannable(p, root, patterns))


def _read_text(path: Path) -> str | None:
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            return None
        raw = path.read_bytes()
    except OSError:
        return None
    if b"\x00" in raw:
        return None
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return None


def scan(root: Path, only_file: str | None = None) -> list[Finding]:
    """Scan project files for hardcoded secrets without leaking secret values."""
    root = Path(root).resolve()
    findings: list[Finding] = []

    for file_path in _iter_files(root, only_file):
        text = _read_text(file_path)
        if text is None:
            continue
        rel = relative_path(str(file_path), root)
        for line_no, line in enumerate(text.splitlines(), start=1):
            matches: list[tuple[str, str]] = []
            for rule_id, pattern in SECRET_PATTERNS:
                for m in pattern.finditer(line):
                    secret = extract_secret(m)
                    if secret:
                        matches.append((rule_id, secret))
            if not matches:
                continue

            primary_rule, primary_secret = matches[0]
            severity = Severity.HIGH if primary_rule in HIGH_SEVERITY_PATTERNS else Severity.MEDIUM
            masked_primary = mask_secret(primary_secret)

            snippet = get_line(root, rel, line_no)
            for _, secret in matches:
                snippet = snippet.replace(secret, mask_secret(secret))

            label = primary_rule.replace("-", " ")
            findings.append(
                Finding(
                    id=f"secrets-{primary_rule}-{rel}-{line_no}",
                    tool="secrets",
                    category=Category.SECURITY,
                    rule_id=primary_rule,
                    severity=severity,
                    file=rel,
                    line=line_no,
                    message=(
                        f"Hardcoded {label} detected ({masked_primary}). "
                        "Move it to an environment variable."
                    ),
                    code_snippet=snippet,
                )
            )
    return findings
