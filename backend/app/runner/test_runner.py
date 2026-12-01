import os
import re
import subprocess
import sys
import time
from pathlib import Path

from pydantic import BaseModel


class RunResult(BaseModel):
    status: str  # passed | failed | no_tests | error | timeout
    passed: int = 0
    failed: int = 0
    errors: int = 0
    duration_s: float = 0.0
    message: str = ""
    output: str = ""


def _count(pattern: str, text: str) -> int:
    match = re.search(pattern, text)
    return int(match.group(1)) if match else 0


def run_tests(project_path: str, timeout: int = 120) -> RunResult:
    project = Path(project_path).expanduser().resolve()
    if not project.is_dir():
        return RunResult(status="error", message=f"Not a folder: {project}")

    started = time.time()
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "--tb=short",
             "-p", "no:cacheprovider"],
            cwd=project,
            # no cached .pyc: a file changed within the same second must never run stale code
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return RunResult(
            status="timeout",
            duration_s=float(timeout),
            message=f"Tests did not finish within {timeout} seconds.",
        )

    output = (proc.stdout + proc.stderr)[-4000:]
    passed = _count(r"(\d+) passed", output)
    failed = _count(r"(\d+) failed", output)
    errors = _count(r"(\d+) errors?", output)
    duration = round(time.time() - started, 2)

    if proc.returncode == 0:
        status, message = "passed", f"{passed} test(s) passed."
    elif proc.returncode == 1:
        status, message = "failed", f"{failed} test(s) failed."
    elif proc.returncode == 5:
        status, message = "no_tests", "No tests found in this project."
    else:
        status = "error"
        message = "Tests could not run (collection or import error)."

    return RunResult(
        status=status, passed=passed, failed=failed, errors=errors,
        duration_s=duration, message=message, output=output,
    )