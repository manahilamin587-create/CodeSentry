"""F5 / K4: AST-based fix guardrails that block AI fixes adding dangerous behaviour.

check_fix(original, fixed) returns a list of reasons. An empty list means allowed.
A pattern that was already in the original is not blocked; only an increase is.
Both snippets are parsed with Python's ``ast`` module so aliases (``from os import
system``), dynamic imports (``__import__("os")``), and dangerous ``getattr``
lookups are caught while safe ``subprocess.run([...], shell=False)`` fixes are
allowed. Falls back to comment-stripped regex inspection only when a snippet
cannot be parsed as standalone Python.
"""
from __future__ import annotations

import ast
import difflib
import io
import re
import textwrap
import tokenize
from collections import Counter
from dataclasses import dataclass, field

MAX_CHANGED_LINES = 40

# --- Regex fallback patterns (used only if a snippet cannot be parsed with ast) ---
_COUNTED = [
    ("eval(", re.compile(r"\beval\s*\(")),
    ("exec(", re.compile(r"\bexec\s*\(")),
    ("os.system(", re.compile(r"\bos\.system\s*\(")),
    ("os.popen(", re.compile(r"\bos\.popen\s*\(")),
    ("shell=True", re.compile(r"\bshell\s*=\s*True\b")),
    ("pickle.loads", re.compile(r"\bpickle\.loads?\s*\(")),
    ("verify=False", re.compile(r"\bverify\s*=\s*False\b")),
    ("hashlib.md5", re.compile(r"\bhashlib\.md5\b")),
    ("hashlib.sha1", re.compile(r"\bhashlib\.sha1\b")),
    ("__import__(", re.compile(r"\b__import__\s*\(")),
]
_YAML_LOAD = re.compile(r"\byaml\.load\s*\(([^)]*)\)")
_IMPORT = re.compile(
    r"^\s*(?:import|from)\s+(socket|requests|urllib|http\.client|ctypes)\b",
    re.MULTILINE,
)
_URL = re.compile(r"https?://[^\s\"'<>)\]]+")
_TRY = re.compile(r"^\s*try\s*:", re.MULTILINE)

# --- AST rules ---
_DANGEROUS_CALLS: dict[str, str] = {
    "eval": "eval(",
    "exec": "exec(",
    "os.system": "os.system(",
    "os.popen": "os.popen(",
    "pickle.loads": "pickle.loads",
    "pickle.load": "pickle.load",
    "hashlib.md5": "hashlib.md5",
    "hashlib.sha1": "hashlib.sha1",
    "__import__": "__import__(",
}

_SAFE_YAML_LOADERS = frozenset(
    {"SafeLoader", "CSafeLoader", "yaml.SafeLoader", "yaml.CSafeLoader"}
)

_SUBPROCESS_EXEC_CALLS = frozenset(
    {
        "subprocess.run",
        "subprocess.Popen",
        "subprocess.call",
        "subprocess.check_call",
        "subprocess.check_output",
    }
)
_SUBPROCESS_ALWAYS_SHELL = frozenset(
    {"subprocess.getoutput", "subprocess.getstatusoutput"}
)

_BLOCKED_IMPORT_ROOTS = ("socket", "requests", "urllib", "http.client", "ctypes")

_DANGEROUS_DIRECT_IMPORTS = {
    "os.system": "os.system(",
    "os.popen": "os.popen(",
}

_DANGEROUS_GETATTR_TARGETS = frozenset({"__builtins__", "builtins"})
_DANGEROUS_GETATTR_ATTRS = frozenset({"__builtins__", "eval", "exec", "__import__"})
_DANGEROUS_GETATTR_PAIRS = frozenset(
    {
        ("os", "system"),
        ("os", "popen"),
        ("pickle", "load"),
        ("pickle", "loads"),
    }
)

_TRY_NODES: tuple[type[ast.AST], ...] = (
    (ast.Try, ast.TryStar) if hasattr(ast, "TryStar") else (ast.Try,)
)


@dataclass
class _AstSummary:
    counts: Counter[str] = field(default_factory=Counter)
    unsafe_yaml: int = 0
    unsafe_subprocess: int = 0
    dangerous_getattr: int = 0
    blocked_imports: set[str] = field(default_factory=set)
    dangerous_direct_imports: set[str] = field(default_factory=set)
    urls: set[str] = field(default_factory=set)
    try_count: int = 0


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
    except (tokenize.TokenError, IndentationError):  # fragment that cannot be tokenized: crude fallback
        return "\n".join(re.sub(r"#.*$", "", ln) for ln in lines)


def _unsafe_yaml_loads_regex(code: str) -> int:
    return sum(
        1
        for m in _YAML_LOAD.finditer(code)
        if "SafeLoader" not in m.group(1) and "CSafeLoader" not in m.group(1)
    )


def _changed_lines(original: str, fixed: str) -> int:
    a, b = original.splitlines(), fixed.splitlines()
    total = 0
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b).get_opcodes():
        if tag != "equal":
            total += max(i2 - i1, j2 - j1)
    return total


def _parse_ast(code: str) -> ast.AST | None:
    """Parse a full module or indented block (e.g. a class method) into an AST."""
    cleaned = textwrap.dedent(code.lstrip("\ufeff"))
    try:
        return ast.parse(cleaned)
    except SyntaxError:
        return None


def _strip_builtins_prefix(name: str) -> str:
    for prefix in ("builtins.", "__builtins__."):
        if name.startswith(prefix):
            return name[len(prefix) :]
    return name


def _resolve_name(node: ast.AST, aliases: dict[str, str]) -> str | None:
    """Resolve Name / Attribute / __import__(...).attr expressions to dotted names."""
    if isinstance(node, ast.Name):
        resolved = aliases.get(node.id, node.id)
        return _strip_builtins_prefix(resolved)

    if isinstance(node, ast.Attribute):
        # Catch __import__("os").system
        if isinstance(node.value, ast.Call):
            inner_callee = _resolve_name(node.value.func, aliases)
            if (
                inner_callee == "__import__"
                and node.value.args
                and isinstance(node.value.args[0], ast.Constant)
                and isinstance(node.value.args[0].value, str)
            ):
                return _strip_builtins_prefix(f"{node.value.args[0].value}.{node.attr}")
        base = _resolve_name(node.value, aliases)
        if base:
            return _strip_builtins_prefix(f"{base}.{node.attr}")
        return None

    if isinstance(node, ast.Subscript):
        # Catch __builtins__["eval"] or builtins["exec"]
        base = _resolve_name(node.value, aliases)
        if (
            base in _DANGEROUS_GETATTR_TARGETS
            and isinstance(node.slice, ast.Constant)
            and isinstance(node.slice.value, str)
        ):
            return node.slice.value
        return None

    return None


def _match_blocked_module(module_name: str) -> str | None:
    for blocked in _BLOCKED_IMPORT_ROOTS:
        if module_name == blocked or module_name.startswith(blocked + "."):
            return blocked
    return None


def _is_safe_yaml_load(node: ast.Call, aliases: dict[str, str]) -> bool:
    for kw in node.keywords:
        if kw.arg == "Loader":
            resolved = _resolve_name(kw.value, aliases)
            return resolved in _SAFE_YAML_LOADERS
    if len(node.args) >= 2:
        resolved = _resolve_name(node.args[1], aliases)
        return resolved in _SAFE_YAML_LOADERS
    return False


def _is_safe_subprocess_call(
    node: ast.Call, aliases: dict[str, str], list_vars: set[str]
) -> bool:
    """Return True only when shell is False/omitted and command is a list or tuple."""
    shell_kw = next((kw for kw in node.keywords if kw.arg == "shell"), None)
    if shell_kw is not None and not (
        isinstance(shell_kw.value, ast.Constant) and shell_kw.value.value is False
    ):
        return False

    # Reject **kwargs because shell=True could be smuggled inside.
    if any(kw.arg is None for kw in node.keywords):
        return False

    cmd_arg: ast.AST | None = (
        node.args[0]
        if node.args
        else next((kw.value for kw in node.keywords if kw.arg == "args"), None)
    )
    if cmd_arg is None:
        return False

    if isinstance(cmd_arg, (ast.List, ast.Tuple)):
        return True
    if isinstance(cmd_arg, ast.Name) and cmd_arg.id in list_vars:
        return True
    return isinstance(cmd_arg, ast.Call) and _resolve_name(cmd_arg.func, aliases) == "shlex.split"


def _is_dangerous_getattr(node: ast.Call, aliases: dict[str, str]) -> bool:
    target = _resolve_name(node.args[0], aliases) if len(node.args) >= 1 else None
    attr_name: str | None = None
    if (
        len(node.args) >= 2
        and isinstance(node.args[1], ast.Constant)
        and isinstance(node.args[1].value, str)
    ):
        attr_name = node.args[1].value

    if target in _DANGEROUS_GETATTR_TARGETS:
        return True
    if attr_name in _DANGEROUS_GETATTR_ATTRS:
        return True
    return (
        target is not None
        and attr_name is not None
        and (target, attr_name) in _DANGEROUS_GETATTR_PAIRS
    )


def _collect_bindings(tree: ast.AST) -> tuple[dict[str, str], set[str]]:
    """Collect import aliases, simple callable aliases, and list/tuple variables."""
    aliases: dict[str, str] = {}
    list_vars: set[str] = set()

    # Pass 1: imports
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.asname:
                    aliases[alias.asname] = alias.name
                else:
                    top = alias.name.split(".")[0]
                    aliases[top] = top
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            for alias in node.names:
                if alias.name == "*":
                    continue
                local = alias.asname or alias.name
                aliases[local] = f"{mod}.{alias.name}" if mod else alias.name

    # Pass 2: simple local assignments (e.g. fn = os.system, cmd = ["echo", x])
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name):
                if isinstance(node.value, (ast.List, ast.Tuple)) or (
                    isinstance(node.value, ast.Call)
                    and _resolve_name(node.value.func, aliases) == "shlex.split"
                ):
                    list_vars.add(target.id)
                else:
                    resolved = _resolve_name(node.value, aliases)
                    if resolved and target.id not in aliases:
                        aliases[target.id] = resolved
        elif (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and isinstance(node.value, (ast.List, ast.Tuple))
        ):
            list_vars.add(node.target.id)

    return aliases, list_vars


def _analyze_ast(tree: ast.AST) -> _AstSummary:
    aliases, list_vars = _collect_bindings(tree)
    summary = _AstSummary()

    for node in ast.walk(tree):
        if isinstance(node, _TRY_NODES):
            summary.try_count += 1

        elif isinstance(node, ast.Import):
            for alias in node.names:
                blocked = _match_blocked_module(alias.name)
                if blocked:
                    summary.blocked_imports.add(blocked)

        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            blocked = _match_blocked_module(mod)
            if blocked:
                summary.blocked_imports.add(blocked)
            for alias in node.names:
                full = f"{mod}.{alias.name}" if mod else alias.name
                sub_blocked = _match_blocked_module(full)
                if sub_blocked:
                    summary.blocked_imports.add(sub_blocked)
                if full in _DANGEROUS_DIRECT_IMPORTS:
                    summary.dangerous_direct_imports.add(full)

        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            for url in _URL.findall(node.value):
                summary.urls.add(url)

        elif isinstance(node, ast.Call):
            callee = _resolve_name(node.func, aliases)

            if callee in _DANGEROUS_CALLS:
                summary.counts[_DANGEROUS_CALLS[callee]] += 1

            if callee == "yaml.load" and not _is_safe_yaml_load(node, aliases):
                summary.unsafe_yaml += 1

            if callee == "getattr" and _is_dangerous_getattr(node, aliases):
                summary.dangerous_getattr += 1

            shell_is_explicit_true = False
            for kw in node.keywords:
                if (
                    kw.arg == "verify"
                    and isinstance(kw.value, ast.Constant)
                    and kw.value.value is False
                ):
                    summary.counts["verify=False"] += 1
                elif (
                    kw.arg == "shell"
                    and isinstance(kw.value, ast.Constant)
                    and kw.value.value is True
                ):
                    summary.counts["shell=True"] += 1
                    shell_is_explicit_true = True

            if callee in _SUBPROCESS_ALWAYS_SHELL or (
                callee in _SUBPROCESS_EXEC_CALLS
                and not shell_is_explicit_true
                and not _is_safe_subprocess_call(node, aliases, list_vars)
            ):
                summary.unsafe_subprocess += 1

    return summary


def _check_regex_fallback(original: str, fixed: str) -> list[str]:
    """Comment-stripped regex fallback for non-parseable Python fragments."""
    reasons: list[str] = []
    old, new = _strip_comments(original), _strip_comments(fixed)

    for label, pattern in _COUNTED:
        if len(pattern.findall(new)) > len(pattern.findall(old)):
            reasons.append(f"the fix adds {label}")

    if _unsafe_yaml_loads_regex(new) > _unsafe_yaml_loads_regex(old):
        reasons.append("the fix adds yaml.load( without SafeLoader")

    new_modules = set(_IMPORT.findall(new)) - set(_IMPORT.findall(old))
    for module in sorted(new_modules):
        reasons.append(f"the fix adds an import of {module}")

    for url in sorted(set(_URL.findall(new)) - set(_URL.findall(old))):
        reasons.append(f"the fix adds a URL that was not in the original ({url})")

    if len(_TRY.findall(new)) < len(_TRY.findall(old)):
        reasons.append("the fix removes a try/except block")

    return reasons


def check_fix(original: str, fixed: str) -> list[str]:
    reasons: list[str] = []

    old_tree = _parse_ast(original)
    new_tree = _parse_ast(fixed)

    if old_tree is not None and new_tree is not None:
        old_s = _analyze_ast(old_tree)
        new_s = _analyze_ast(new_tree)

        ordered_labels = [
            "eval(",
            "exec(",
            "os.system(",
            "os.popen(",
            "shell=True",
            "pickle.loads",
            "pickle.load",
            "verify=False",
            "hashlib.md5",
            "hashlib.sha1",
            "__import__(",
        ]
        reported_labels: set[str] = set()
        for label in ordered_labels:
            if new_s.counts[label] > old_s.counts[label]:
                reasons.append(f"the fix adds {label}")
                reported_labels.add(label)

        for direct in sorted(new_s.dangerous_direct_imports - old_s.dangerous_direct_imports):
            label = _DANGEROUS_DIRECT_IMPORTS[direct]
            if label not in reported_labels:
                reasons.append(f"the fix imports {direct} ({label})")

        if new_s.unsafe_yaml > old_s.unsafe_yaml:
            reasons.append("the fix adds yaml.load( without SafeLoader")

        if new_s.unsafe_subprocess > old_s.unsafe_subprocess:
            reasons.append(
                "the fix adds an unsafe subprocess call (use a list/tuple command with shell=False)"
            )

        if new_s.dangerous_getattr > old_s.dangerous_getattr:
            reasons.append("the fix adds a dangerous getattr() lookup")

        for module in sorted(new_s.blocked_imports - old_s.blocked_imports):
            reasons.append(f"the fix adds an import of {module}")

        for url in sorted(new_s.urls - old_s.urls):
            reasons.append(f"the fix adds a URL that was not in the original ({url})")

        if new_s.try_count < old_s.try_count:
            reasons.append("the fix removes a try/except block")
    else:
        reasons.extend(_check_regex_fallback(original, fixed))

    changed = _changed_lines(original, fixed)
    if changed > MAX_CHANGED_LINES:
        reasons.append(f"the fix changes {changed} lines (limit {MAX_CHANGED_LINES})")

    return reasons
