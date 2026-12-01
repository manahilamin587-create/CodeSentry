import ast
import hashlib
from pathlib import Path

from app.ai.context import read_source
from app.ai.fixer import Proposal


class ApplyError(Exception):
    pass


def apply_proposal(proposal: Proposal, root: Path) -> str:
    """Write an approved fix to disk. Returns the original file text (for rollback)."""
    root = Path(root).resolve()
    path = (root / proposal.file).resolve()
    if not path.is_relative_to(root):
        raise ApplyError("The file is outside the project.")

    source = read_source(root, proposal.file)
    if source is None:
        raise ApplyError("Could not read the file.")

    # Refuse to apply if the file changed after the fix was proposed
    if hashlib.sha256(source.encode("utf-8")).hexdigest() != proposal.file_sha256:
        raise ApplyError(
            "The file changed after the fix was proposed. Request a new proposal."
        )

    lines = source.splitlines()
    new_lines = (
        lines[: proposal.start_line - 1]
        + proposal.fixed_block.splitlines()
        + lines[proposal.end_line :]
    )
    new_text = "\n".join(new_lines) + ("\n" if source.endswith("\n") else "")

    try:
        ast.parse(new_text.lstrip("\ufeff"))
    except SyntaxError as e:
        raise ApplyError(f"The fix is not valid Python (line {e.lineno}). Nothing was changed.")

    path.write_text(new_text, encoding="utf-8")
    return source

def _fixed_text(source: str, proposal: Proposal) -> str:
    lines = source.splitlines()
    new_lines = (
        lines[: proposal.start_line - 1]
        + proposal.fixed_block.splitlines()
        + lines[proposal.end_line :]
    )
    return "\n".join(new_lines) + ("\n" if source.endswith("\n") else "")


def rollback_proposal(proposal: Proposal, root: Path, original_source: str) -> None:
    """Restore the original file text saved when the fix was applied."""
    root = Path(root).resolve()
    path = (root / proposal.file).resolve()
    if not path.is_relative_to(root):
        raise ApplyError("The file is outside the project.")

    current = read_source(root, proposal.file)
    if current is None:
        raise ApplyError("Could not read the file.")

    # Only roll back if the file is exactly as the fix left it,
    # so we never overwrite edits the developer made afterwards.
    if current != _fixed_text(original_source, proposal):
        raise ApplyError(
            "The file was changed after the fix was applied. Rollback was refused "
            "so your later edits are not lost."
        )

    path.write_text(original_source, encoding="utf-8")