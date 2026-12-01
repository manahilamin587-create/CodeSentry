import subprocess
from pathlib import Path


class ToolSkipped(Exception):
    """Raised when a tool has nothing to do. This is not an error."""


def normalize_path(raw: str) -> Path:
    """Clean quotes/spaces, expand ~, return an absolute path."""
    return Path(raw.strip().strip('"').strip("'")).expanduser().resolve()


def resolve_target(root: Path, only_file: str | None) -> Path:
    """What a scanner should check: the whole project, or one file inside it."""
    if not only_file:
        return root
    target = (root / only_file).resolve()
    if not target.is_relative_to(root) or not target.is_file():
        raise ValueError(f"File not found in project: {only_file}")
    return target


def run_tool(args: list[str], cwd: Path | None = None) -> str:
    """Run a command and return its output.

    Scanners exit with a non-zero code when they find issues,
    so a non-zero exit is not treated as a failure.
    """
    try:
        result = subprocess.run(
            args, capture_output=True, text=True, timeout=120,
            cwd=cwd, encoding="utf-8", errors="replace",
        )
    except FileNotFoundError:
        raise RuntimeError(f"Tool not found: {args[0]}")
    return result.stdout


def relative_path(filename: str, root: Path) -> str:
    try:
        rel = Path(filename).resolve().relative_to(root.resolve())
    except ValueError:
        rel = Path(filename)
    return str(rel).replace("\\", "/")


def get_line(root: Path, rel_file: str, line: int) -> str:
    try:
        lines = (root / rel_file).read_text(
            encoding="utf-8", errors="replace"
        ).splitlines()
        return lines[line - 1].strip()
    except (OSError, IndexError):
        return ""