"""F5: block AI fixes that ADD something dangerous.

check_fix(original, fixed) returns a list of reasons. An empty list means allowed.
A pattern that was already in the original is not blocked; only an increase is.
"""
import io
import re
import tokenize

MAX_CHANGED_LINES = 40

# (label, regex). Counted in comment-free code; the fix is blocked if the count goes up.
_COUNTED = [
    ("eval(", re.compile(r"\beval\s*\(")),
    ("exec(", re.compile(r"\bexec\s*\(")),
    ("os.system(", re.compile(r"\bos\.system\s*\(")),
    ("shell=True", re.compile(r"\bshell\s*=\s*True\b")),
    ("pickle.loads", re.compile(r"\bpickle\.loads?\s*\(")),
    ("verify=False", re.compile(r"\bverify\s*=\s*False\b")),
    ("hashlib.md5", re.compile(r"\bhashlib\.md5\b")),
    ("hashlib.sha1", re.compile(r"\bhashlib\.sha1\b")),
]
_YAML_LOAD = re.compile(r"\byaml\.load\s*\(([^)]*)\)")
_IMPORT = re.compile(r"^\s*(?:import|from)\s+(socket|requests|urllib)\b", re.MULTILINE)
_URL = re.compile(r"https?://[^\s\"'<>)\]]+")
_TRY = re.compile(r"^\s*try\s*:", re.MULTILINE)


def _strip_comments(code: str) -> str:
    """Remove # comments so text hidden in a comment cannot hide or fake a pattern."""
    lines = code.splitlines()
    try:
        out = list(lines)
        for tok in tokenize.generate_tokens(io.StringIO(code).readline):
            if tok.type == tokenize.COMMENT:
                row, col = tok.start
                out[row - 1] = out[row - 1][:col]
        return "\n".join(out)
    except Exception:  # fragment that cannot be tokenized: crude fallback
        return "\n".join(re.sub(r"#.*$", "", ln) for ln in lines)


def _unsafe_yaml_loads(code: str) -> int:
    return sum(1 for m in _YAML_LOAD.finditer(code) if "SafeLoader" not in m.group(1))


def _changed_lines(original: str, fixed: str) -> int:
    import difflib

    a, b = original.splitlines(), fixed.splitlines()
    total = 0
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b).get_opcodes():
        if tag != "equal":
            total += max(i2 - i1, j2 - j1)
    return total


def check_fix(original: str, fixed: str) -> list[str]:
    reasons: list[str] = []
    old, new = _strip_comments(original), _strip_comments(fixed)

    for label, pattern in _COUNTED:
        if len(pattern.findall(new)) > len(pattern.findall(old)):
            reasons.append(f"the fix adds {label}")

    if _unsafe_yaml_loads(new) > _unsafe_yaml_loads(old):
        reasons.append("the fix adds yaml.load( without SafeLoader")

    if "subprocess" in new and "subprocess" not in old:
        reasons.append("the fix adds subprocess, which the original did not use")

    new_modules = set(_IMPORT.findall(new)) - set(_IMPORT.findall(old))
    for module in sorted(new_modules):
        reasons.append(f"the fix adds an import of {module}")

    for url in sorted(set(_URL.findall(new)) - set(_URL.findall(old))):
        reasons.append(f"the fix adds a URL that was not in the original ({url})")

    if len(_TRY.findall(new)) < len(_TRY.findall(old)):
        reasons.append("the fix removes a try/except block")

    changed = _changed_lines(original, fixed)
    if changed > MAX_CHANGED_LINES:
        reasons.append(f"the fix changes {changed} lines (limit {MAX_CHANGED_LINES})")

    return reasons
