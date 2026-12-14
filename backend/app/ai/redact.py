"""F4: hide secrets before any code is sent to the AI. Files on disk are never changed."""
import re

from app.scanners.secret_patterns import SECRET_PATTERNS

REDACTED = "[REDACTED]"
_PRIVATE_BLOCK = re.compile(
    r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----.*?(?:-----END (?:[A-Z0-9 ]+ )?PRIVATE KEY-----|\Z)",
    re.DOTALL,
)


def _redact_line(line: str) -> tuple[str, int]:
    count = 0
    for name, pattern in SECRET_PATTERNS:
        if name == "private-key":
            continue  # handled as a whole block
        pos = 0
        while True:
            m = pattern.search(line, pos)
            if not m:
                break
            start, end = m.span(m.lastindex) if m.lastindex else m.span()
            line = line[:start] + REDACTED + line[end:]
            count += 1
            pos = start + len(REDACTED)
    return line, count


def redact_lines(lines: list[str]) -> tuple[list[str], int]:
    """Same number of lines out as in, so line numbers stay correct."""
    if not lines:
        return [], 0
    text, total = _PRIVATE_BLOCK.subn(
        lambda m: REDACTED + "\n" * m.group(0).count("\n"), "\n".join(lines)
    )
    out = []
    for line in text.split("\n"):
        clean, n = _redact_line(line)
        out.append(clean)
        total += n
    return out, total


def redact(text: str) -> tuple[str, int]:
    lines, count = redact_lines(text.split("\n"))
    return "\n".join(lines), count
