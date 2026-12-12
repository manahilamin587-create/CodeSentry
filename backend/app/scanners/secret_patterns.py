import re

SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("aws-access-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("private-key", re.compile(r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----")),
    (
        "hardcoded-secret",
        re.compile(
            r"(?i)\b\w*(?:api[_-]?key|secret|token|password|passwd)\w*[\"']?\s*[:=]\s*([\"'])(?!\[REDACTED\])([^\"'\r\n]{8,})\1"
        ),
    ),
    (
        "env-secret",
        re.compile(
            r"(?i)^\s*(?:export\s+)?[A-Za-z0-9_]*(?:api[_-]?key|secret|token|password|passwd)[A-Za-z0-9_]*\s*[:=]\s*(?!\[REDACTED\])(?=[A-Za-z0-9_\-]{8,}(?:\s|$|#))(?=[A-Za-z0-9_\-]*[0-9])([A-Za-z0-9_\-]{8,})(?=\s|$|#)"
        ),
    ),
    (
        "generic-secret-token",
        re.compile(
            r"([\"'])(?=[A-Za-z0-9_\-]{20,}\1)(?=[A-Za-z0-9_\-]*[A-Za-z])(?=[A-Za-z0-9_\-]*[0-9])(?!\[REDACTED\])([A-Za-z0-9_\-]{20,})\1"
        ),
    ),
]

PATTERNS = SECRET_PATTERNS

HIGH_SEVERITY_PATTERNS = {"aws-access-key", "private-key"}


def extract_secret(match: re.Match[str]) -> str:
    """Return the matched secret value from a pattern match."""
    if match.lastindex:
        return match.group(match.lastindex)
    return match.group(0)
