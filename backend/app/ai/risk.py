"""G4: a simple, explainable risk level for a proposed fix. A rule of thumb, not a guarantee."""
import os
from pathlib import Path

from app.ai.guardrails import _changed_lines

_SKIP = {".venv", "venv", "node_modules", ".git", "__pycache__"}


def has_tests(root: Path) -> bool:
    for _dir, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in _SKIP]
        if os.path.basename(_dir) == "tests":
            return True
        for f in files:
            if f.endswith(".py") and (f.startswith("test_") or f.endswith("_test.py")):
                return True
    return False


def assess(finding, original: str, fixed: str, root: Path) -> tuple[str, list[str]]:
    points = 0
    reasons: list[str] = []

    severity = finding.severity.value
    if severity == "HIGH":
        points += 2
        reasons.append("High severity finding")
    elif severity == "MEDIUM":
        points += 1
        reasons.append("Medium severity finding")

    changed = _changed_lines(original, fixed)
    if changed > 20:
        points += 2
        reasons.append(f"changes {changed} lines")
    elif changed >= 6:
        points += 1
        reasons.append(f"changes {changed} lines")

    if not has_tests(Path(root)):
        points += 2
        reasons.append("project has no tests to check the fix")

    if not reasons:
        reasons.append("small change and the project has tests")

    level = "Low" if points <= 1 else "Medium" if points <= 3 else "High"
    return level, reasons
