import ast
import fnmatch
import re
from pathlib import Path

from pydantic import BaseModel

IGNORED_DIRS = {
    ".venv", "venv", ".git", "__pycache__", "node_modules",
    ".mypy_cache", ".ruff_cache", ".pytest_cache",
}
JS_EXTENSIONS = {".js", ".jsx", ".ts", ".tsx"}
TEST_DIRS = {"tests", "test", "__tests__"}
TEST_FILE_PATTERNS = (
    "test_*.py",
    "*_test.py",
    "conftest.py",
    "*.test.js",
    "*.spec.js",
    "*.test.jsx",
    "*.spec.jsx",
    "*.test.ts",
    "*.spec.ts",
    "*.test.tsx",
    "*.spec.tsx",
)

MAX_FILE_BYTES = 1_000_000  # larger files are skipped with a visible reason

class FileInfo(BaseModel):
    path: str
    lines: int = 0
    imports: list[str] = []
    functions: list[str] = []
    classes: list[str] = []
    parse_error: str | None = None
    skipped: str | None = None


class ProjectInfo(BaseModel):
    root: str
    files: list[FileInfo]
    dependencies: list[str]
    local_dependency_map: dict[str, list[str]]


def load_ignore_patterns(root: Path) -> list[str]:
    """Read ignore rules from .codesentryignore (one pattern per line)."""
    ignore_file = Path(root) / ".codesentryignore"
    if not ignore_file.is_file():
        return []
    patterns: list[str] = []
    for raw in ignore_file.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if line and not line.startswith("#"):
            patterns.append(line.replace("\\", "/"))
    return patterns


def is_test_path(rel_path: str) -> bool:
    """Return True when rel_path belongs to a test folder or test file."""
    norm = rel_path.replace("\\", "/").lstrip("./")
    parts = [p for p in norm.split("/") if p]
    if any(part.lower() in TEST_DIRS for part in parts[:-1]):
        return True
    name = parts[-1] if parts else ""
    return any(fnmatch.fnmatch(name.lower(), pat) for pat in TEST_FILE_PATTERNS)


def is_ignored_path(
    rel_path: str,
    ignore_patterns: list[str] | None = None,
    exclude_tests: bool = False,
) -> bool:
    """Check whether rel_path should be skipped due to exclude_tests or .codesentryignore."""
    norm = rel_path.replace("\\", "/").lstrip("./")
    if exclude_tests and is_test_path(norm):
        return True
    if not ignore_patterns:
        return False
    parts = [p for p in norm.split("/") if p]
    name = parts[-1] if parts else norm
    for pat in ignore_patterns:
        clean = pat.strip("/")
        if not clean:
            continue
        if pat.endswith("/") and (norm.startswith(clean + "/") or clean in parts[:-1]):
            return True
        if fnmatch.fnmatch(norm, clean) or fnmatch.fnmatch(name, clean):
            return True
        if "/" not in clean and clean in parts:
            return True
    return False


def _find_files_by_suffix(
    root: Path,
    suffixes: set[str],
    exclude_tests: bool = False,
    ignore_patterns: list[str] | None = None,
) -> list[Path]:
    patterns = ignore_patterns if ignore_patterns is not None else load_ignore_patterns(root)
    result: list[Path] = []
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in suffixes:
            continue
        rel_parts = p.relative_to(root).parts
        if any(part in IGNORED_DIRS for part in rel_parts):
            continue
        rel = "/".join(rel_parts)
        if is_ignored_path(rel, patterns, exclude_tests=exclude_tests):
            continue
        result.append(p)
    return result


def find_python_files(
    root: Path,
    exclude_tests: bool = False,
    ignore_patterns: list[str] | None = None,
) -> list[Path]:
    return _find_files_by_suffix(
        root, {".py"}, exclude_tests=exclude_tests, ignore_patterns=ignore_patterns
    )


def find_js_files(
    root: Path,
    exclude_tests: bool = False,
    ignore_patterns: list[str] | None = None,
) -> list[Path]:
    return _find_files_by_suffix(
        root, JS_EXTENSIONS, exclude_tests=exclude_tests, ignore_patterns=ignore_patterns
    )


def analyze_file(path: Path, root: Path) -> FileInfo:
    rel = str(path.relative_to(root)).replace("\\", "/")
    try:
        size = path.stat().st_size
        if size > MAX_FILE_BYTES:
            return FileInfo(
                path=rel,
                skipped=f"file too large ({size // 1000} KB, limit {MAX_FILE_BYTES // 1000} KB)",
            )
        source = path.read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        return FileInfo(path=rel, skipped="not UTF-8 text")
    except OSError as e:
        return FileInfo(path=rel, skipped=f"cannot read file ({e.strerror or 'error'})")
    info = FileInfo(path=rel, lines=len(source.splitlines()))
    try:
        tree = ast.parse(source.lstrip("\ufeff"))
    except SyntaxError as e:
        info.parse_error = f"line {e.lineno}: {e.msg}"
        return info

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            info.imports += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            info.imports.append(node.module)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            info.functions.append(node.name)
        elif isinstance(node, ast.ClassDef):
            info.classes.append(node.name)
    return info


_JS_IMPORT_RE = re.compile(
    r"""(?:import\s+[^;]*?\s+from\s+|import\s+|require\s*\()\s*["']([^"']+)["']"""
)
_JS_FUNC_RE = re.compile(r"\bfunction\s+([A-Za-z_$][\w$]*)\s*\(")


def analyze_js_file(path: Path, root: Path) -> FileInfo:
    rel = str(path.relative_to(root)).replace("\\", "/")
    try:
        size = path.stat().st_size
        if size > MAX_FILE_BYTES:
            return FileInfo(
                path=rel,
                skipped=f"file too large ({size // 1000} KB, limit {MAX_FILE_BYTES // 1000} KB)",
            )
        source = path.read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        return FileInfo(path=rel, skipped="not UTF-8 text")
    except OSError as e:
        return FileInfo(path=rel, skipped=f"cannot read file ({e.strerror or 'error'})")

    imports = _JS_IMPORT_RE.findall(source)
    functions = _JS_FUNC_RE.findall(source)
    return FileInfo(
        path=rel,
        lines=len(source.splitlines()),
        imports=imports,
        functions=functions,
    )


def read_requirements(root: Path) -> list[str]:
    names: set[str] = set()
    for req in root.rglob("requirements*.txt"):
        if any(part in IGNORED_DIRS for part in req.relative_to(root).parts):
            continue
        for line in req.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.split("#")[0].strip()
            if line and not line.startswith("-"):
                names.add(re.split(r"[=<>!~\[;\s]", line)[0].lower())
    return sorted(names)


def read_package_deps(root: Path) -> list[str]:
    import json

    names: set[str] = set()
    for pkg in root.rglob("package.json"):
        if any(part in IGNORED_DIRS for part in pkg.relative_to(root).parts):
            continue
        try:
            data = json.loads(pkg.read_text(encoding="utf-8", errors="replace"))
        except ValueError:
            continue
        for section in ("dependencies", "devDependencies"):
            deps = data.get(section)
            if isinstance(deps, dict):
                names.update(str(k).lower() for k in deps.keys())
    return sorted(names)


def build_local_map(files: list[FileInfo]) -> dict[str, list[str]]:
    stems = {Path(f.path).stem: f.path for f in files}
    result: dict[str, list[str]] = {}
    for f in files:
        deps = set()
        for imp in f.imports:
            clean = imp.lstrip("./")
            top = Path(clean).stem if "/" in clean else clean.split(".")[0]
            if top in stems and stems[top] != f.path:
                deps.add(stems[top])
        result[f.path] = sorted(deps)
    return result


def parse_project(root_path: str | Path, exclude_tests: bool = False) -> ProjectInfo:
    root = Path(root_path).resolve()
    patterns = load_ignore_patterns(root)
    py_files = [
        analyze_file(p, root)
        for p in find_python_files(root, exclude_tests=exclude_tests, ignore_patterns=patterns)
    ]
    js_files = [
        analyze_js_file(p, root)
        for p in find_js_files(root, exclude_tests=exclude_tests, ignore_patterns=patterns)
    ]
    files = sorted(py_files + js_files, key=lambda f: f.path)
    deps = sorted(set(read_requirements(root)) | set(read_package_deps(root)))
    return ProjectInfo(
        root=str(root),
        files=files,
        dependencies=deps,
        local_dependency_map=build_local_map(files),
    )