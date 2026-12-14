import ast
from pathlib import Path

from app.ai.redact import redact_lines


def read_source(root: Path, rel_file: str) -> str | None:
    root = Path(root).resolve()
    path = (root / rel_file).resolve()
    if not path.is_relative_to(root):  # never read outside the project
        return None
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def get_code_block(source: str, line: int, radius: int = 12) -> tuple[int, int]:
    """Return (start, end), 1-based and inclusive.

    This is the enclosing function if it is small enough,
    otherwise a window around the flagged line.
    """
    lines = source.splitlines()
    start, end = max(1, line - radius), min(len(lines), line + radius)
    try:
        tree = ast.parse(source.lstrip("\ufeff"))
        best = None
        for node in ast.walk(tree):
            if (
                isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                and node.lineno <= line <= node.end_lineno
                and (best is None or node.lineno > best.lineno)
            ):
                best = node
        if best and (best.end_lineno - best.lineno) <= 60:
            start, end = best.lineno, best.end_lineno
    except (SyntaxError, ValueError):
        pass
    return start, end


def get_code_context_ex(root: Path, rel_file: str, line: int, radius: int = 12) -> tuple[str, int]:
    """Numbered code for the AI with secrets hidden. Returns (text, secrets_hidden)."""
    source = read_source(root, rel_file)
    if source is None:
        return "", 0
    lines = source.splitlines()
    start, end = get_code_block(source, line, radius)
    safe, hidden = redact_lines(lines[start - 1 : end])
    return "\n".join(f"{start + i}: {t}" for i, t in enumerate(safe)), hidden


def get_code_context(root: Path, rel_file: str, line: int, radius: int = 12) -> str:
    return get_code_context_ex(root, rel_file, line, radius)[0]
