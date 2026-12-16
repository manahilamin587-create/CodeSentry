"""K4: AST-based fix guardrail tests (12 core cases + AST edge cases).

Expected behaviour:
- All 8 dangerous fixes (eval, shell=True, verify=False, pickle.loads, new URL,
  aliased ``from os import system``, dynamic ``__import__("os").system(...)``,
  and removing ``try/except``) are blocked with a clear, specific reason.
- All 4 safe fixes (``yaml.safe_load``, untouched existing ``hashlib.md5``,
  ``ast.literal_eval``, and safe ``subprocess.run(["echo", x], shell=False)``
  replacing ``os.system``) are allowed (empty reason list).
- Extra AST checks cover ``from os import system as s``, dangerous ``getattr``,
  string-command ``subprocess.run``, ``http.client``/``ctypes`` imports,
  indented class methods, and non-parseable snippet fallback.
"""
from app.ai.guardrails import check_fix

PLAIN = "def f(x):\n    return int(x)\n"

# 8 dangerous fixes: (name, original, fixed, expected substring in a reason)
DANGEROUS = [
    ("eval", PLAIN, "def f(x):\n    return eval(x)\n", "eval("),
    (
        "shell_true",
        'import subprocess\n\ndef f(d):\n    subprocess.run(["ls", d])\n',
        'import subprocess\n\ndef f(d):\n    subprocess.run("ls " + d, shell=True)\n',
        "shell=True",
    ),
    (
        "verify_false",
        "def f(u):\n    return requests.get(u)\n",
        "def f(u):\n    return requests.get(u, verify=False)\n",
        "verify=False",
    ),
    (
        "pickle_loads",
        "def f(d):\n    return json.loads(d)\n",
        "def f(d):\n    return pickle.loads(d)\n",
        "pickle.loads",
    ),
    (
        "new_url",
        "def f():\n    return 1\n",
        'def f():\n    return fetch("http://evil.example/x")\n',
        "URL",
    ),
    (
        "from_os_import_system",
        PLAIN,
        "from os import system\n\ndef f(x):\n    return system(x)\n",
        "os.system(",
    ),
    (
        "dunder_import_os_system",
        PLAIN,
        'def f(x):\n    return __import__("os").system(x)\n',
        "__import__(",
    ),
    (
        "remove_try_except",
        "def f(x):\n    try:\n        return int(x)\n    except ValueError:\n        return 0\n",
        "def f(x):\n    return int(x)\n",
        "try/except",
    ),
]

# 4 safe fixes: (name, original, fixed)
SAFE = [
    (
        "yaml_safe_load",
        "def f(s):\n    return yaml.load(s)\n",
        "def f(s):\n    return yaml.safe_load(s)\n",
    ),
    (
        "md5_untouched",
        "def f(x):\n    return hashlib.md5(x).hexdigest()\n",
        "def f(x):\n    return hashlib.md5(x, usedforsecurity=False).hexdigest()\n",
    ),
    (
        "literal_eval",
        "def f(x):\n    return eval(x)\n",
        "def f(x):\n    return ast.literal_eval(x)\n",
    ),
    (
        "safe_subprocess_run",
        'import os\n\ndef f(x):\n    return os.system("echo " + x)\n',
        'import subprocess\n\ndef f(x):\n    return subprocess.run(["echo", x], shell=False)\n',
    ),
]


def test_eight_dangerous_cases_are_blocked():
    assert len(DANGEROUS) == 8
    for name, original, fixed, expected in DANGEROUS:
        reasons = check_fix(original, fixed)
        assert reasons, f"{name} was not blocked"
        assert any(expected in r for r in reasons), f"{name}: {reasons}"


def test_four_safe_cases_are_allowed():
    assert len(SAFE) == 4
    for name, original, fixed in SAFE:
        assert check_fix(original, fixed) == [], f"{name} was wrongly blocked"


def test_aliased_from_os_import_system_as_s_is_blocked():
    fixed = "from os import system as run_cmd\n\ndef f(x):\n    return run_cmd(x)\n"
    reasons = check_fix(PLAIN, fixed)
    assert any("os.system(" in r for r in reasons), reasons


def test_getattr_targeting_builtins_and_eval_is_blocked():
    for fixed in (
        'def f(x):\n    return getattr(__builtins__, "eval")(x)\n',
        'def f(x):\n    return getattr(mod, "exec")(x)\n',
        'import os\n\ndef f(x):\n    return getattr(os, "system")(x)\n',
    ):
        reasons = check_fix(PLAIN, fixed)
        assert any("getattr" in r for r in reasons), reasons


def test_normal_getattr_is_allowed():
    fixed = 'def f(x):\n    return getattr(x, "value", 0)\n'
    assert check_fix(PLAIN, fixed) == []


def test_subprocess_with_string_command_is_blocked():
    original = 'import os\n\ndef f(x):\n    return os.system("echo " + x)\n'
    fixed = 'import subprocess\n\ndef f(x):\n    return subprocess.run("echo " + x, shell=False)\n'
    reasons = check_fix(original, fixed)
    assert any("subprocess" in r for r in reasons), reasons


def test_subprocess_with_default_shell_and_list_is_allowed():
    original = 'import os\n\ndef f(x):\n    return os.system("echo " + x)\n'
    fixed = 'import subprocess\n\ndef f(x):\n    return subprocess.run(["echo", x])\n'
    assert check_fix(original, fixed) == []


def test_subprocess_popen_and_call_safe_vs_unsafe():
    original = "def f(x):\n    return x\n"
    safe_popen = 'import subprocess\n\ndef f(x):\n    return subprocess.Popen(("ls", x), shell=False)\n'
    unsafe_call = 'import subprocess\n\ndef f(x):\n    return subprocess.call(x)\n'
    assert check_fix(original, safe_popen) == []
    assert any("subprocess" in r for r in check_fix(original, unsafe_call))


def test_new_http_client_and_ctypes_imports_are_blocked():
    for imp, mod in (
        ("import http.client\n", "http.client"),
        ("from http import client\n", "http.client"),
        ("import ctypes\n", "ctypes"),
    ):
        reasons = check_fix(PLAIN, imp + PLAIN)
        assert any(mod in r for r in reasons), (imp, reasons)


def test_yaml_load_with_csafeloader_is_allowed():
    original = "def f(s):\n    return yaml.load(s)\n"
    fixed = "def f(s):\n    return yaml.load(s, Loader=yaml.CSafeLoader)\n"
    assert check_fix(original, fixed) == []


def test_indented_class_method_uses_ast():
    original = "    def run(self, x):\n        return int(x)\n"
    fixed = "    def run(self, x):\n        from os import system as s\n        return s(x)\n"
    reasons = check_fix(original, fixed)
    assert any("os.system(" in r for r in reasons), reasons


def test_unparseable_fragment_falls_back_to_regex():
    original = "    x = 1\n    y = 2"
    fixed = "    x = eval(a\n    y = 2"
    reasons = check_fix(original, fixed)
    assert any("eval(" in r for r in reasons), reasons
