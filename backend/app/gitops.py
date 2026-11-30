import subprocess
from pathlib import Path


class GitError(Exception):
    pass


def _git(root: Path, *args: str) -> str:
    try:
        proc = subprocess.run(
            ["git", *args], cwd=root, capture_output=True, text=True, timeout=30
        )
    except FileNotFoundError:
        raise GitError("Git is not installed or not on the PATH.")
    if proc.returncode != 0:
        raise GitError((proc.stderr or proc.stdout).strip())
    return proc.stdout.strip()


def is_git_repo(root: Path) -> bool:
    try:
        _git(root, "rev-parse", "--is-inside-work-tree")
        return True
    except GitError:
        return False


def _identity_args(root: Path) -> list[str]:
    """Use a fallback author only if the project has no Git identity set."""
    try:
        _git(root, "config", "user.name")
        _git(root, "config", "user.email")
        return []
    except GitError:
        return ["-c", "user.name=CodeSentry", "-c", "user.email=codesentry@localhost"]


def commit_fix(root: Path, rel_file: str, proposal_id: int, message: str) -> dict:
    """Commit the already-applied change of one file on its own branch."""
    root = Path(root).resolve()
    if not is_git_repo(root):
        raise GitError("This project is not a Git repository, so nothing was committed.")

    previous = _git(root, "rev-parse", "--abbrev-ref", "HEAD")
    branch = f"codesentry/fix-{proposal_id}"
    _git(root, "checkout", "-b", branch)  # the applied change comes along
    _git(root, "add", "--", rel_file)
    _git(root, *_identity_args(root), "commit", "-m", message)
    commit = _git(root, "rev-parse", "--short", "HEAD")
    return {"branch": branch, "commit": commit, "previous_branch": previous}