"""K6: safe loading of a public GitHub repository for scanning.

Only https://github.com/<owner>/<repo> (optionally ending in .git) is accepted.
The repo is cloned shallowly into a temp folder named cs_repo_*, never executed,
and removed again by cleanup_temp_repo().
"""
import os
import re
import shutil
import stat
import subprocess
import tempfile
from pathlib import Path

TEMP_PREFIX = "cs_repo_"
CLONE_TIMEOUT_S = 60

_URL = re.compile(
    r"^https://github\.com/(?P<owner>[A-Za-z0-9][A-Za-z0-9-]{0,38})"
    r"/(?P<repo>[A-Za-z0-9_.-]{1,100}?)(?:\.git)?/?$"
)


class CloneFailed(Exception):
    """The repository is missing, private, or git could not clone it."""


class CloneTimeout(Exception):
    """The clone took longer than CLONE_TIMEOUT_S seconds."""


def parse_github_url(raw: str) -> str:
    """Return the clean https URL, or raise ValueError."""
    if not isinstance(raw, str):
        raise ValueError("Repository URL must be text.")
    url = raw.strip()
    m = _URL.match(url)
    if not m or m.group("repo") in {".", ".."} or m.group("repo").startswith("-"):
        raise ValueError("Only https://github.com/<owner>/<repo> links are accepted.")
    return f"https://github.com/{m.group('owner')}/{m.group('repo')}"


def is_github_url(raw: str) -> bool:
    try:
        parse_github_url(raw)
        return True
    except ValueError:
        return False


def _git_env() -> dict:
    env = dict(os.environ)
    env["GIT_TERMINAL_PROMPT"] = "0"  # fail at once instead of asking for a password
    env["GCM_INTERACTIVE"] = "never"
    return env


def clone_temp_repo(url: str) -> tuple[Path, str]:
    """Shallow-clone into a new temp folder. Returns (folder, short commit sha)."""
    clean = parse_github_url(url)  # raises ValueError for anything unsafe
    dest = Path(tempfile.mkdtemp(prefix=TEMP_PREFIX))
    try:
        subprocess.run(
            ["git", "-c", "protocol.allow=never", "-c", "protocol.https.allow=always",
             "-c", "core.symlinks=false",
             "clone", "--depth", "1", "--single-branch", "--no-tags", "--", clean, str(dest)],
            capture_output=True, text=True, timeout=CLONE_TIMEOUT_S, env=_git_env(), check=True,
        )
        sha = subprocess.run(
            ["git", "-C", str(dest), "rev-parse", "--short", "HEAD"],
            capture_output=True, text=True, timeout=15, env=_git_env(), check=True,
        ).stdout.strip()
    except subprocess.TimeoutExpired:
        cleanup_temp_repo(dest)
        raise CloneTimeout(f"Cloning took longer than {CLONE_TIMEOUT_S} seconds.")
    except subprocess.CalledProcessError:
        cleanup_temp_repo(dest)
        raise CloneFailed("Could not clone: the repository was not found, is private, or git failed.")
    except Exception:
        cleanup_temp_repo(dest)
        raise
    return dest, sha


def _make_writable_and_retry(func, path, *_):
    """Windows keeps .git files read-only; unlock them and try again."""
    os.chmod(path, stat.S_IWRITE)
    func(path)


def cleanup_temp_repo(path: Path) -> None:
    """Delete a folder made by clone_temp_repo. Refuses to touch anything else."""
    try:
        p = Path(path).resolve()
        tmp_root = Path(tempfile.gettempdir()).resolve()
        if not (p.name.startswith(TEMP_PREFIX) and p.parent == tmp_root and p.is_dir()):
            return
        try:
            shutil.rmtree(p, onexc=_make_writable_and_retry)  # Python 3.12+
        except TypeError:
            shutil.rmtree(p, onerror=_make_writable_and_retry)
    except OSError as e:
        print(f"[repo_loader] could not delete {path}: {e}")