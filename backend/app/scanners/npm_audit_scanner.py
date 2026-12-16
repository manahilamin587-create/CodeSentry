import json
import shutil
import subprocess
from pathlib import Path

from app.models.finding import Category, Finding, Severity
from app.parser.project_parser import IGNORED_DIRS
from app.scanners.base import ToolSkipped, resolve_target

_SEV_MAP = {
    "critical": Severity.HIGH,
    "high": Severity.HIGH,
    "moderate": Severity.MEDIUM,
    "medium": Severity.MEDIUM,
    "low": Severity.LOW,
    "info": Severity.LOW,
}


def _parse_npm_audit_json(stdout: str, rel_file: str = "package-lock.json") -> list[Finding]:
    """Parse npm audit --json output (v7+ vulnerabilities or legacy advisories)."""
    if not stdout.strip():
        return []
    data = json.loads(stdout)
    findings: list[Finding] = []

    vulns = data.get("vulnerabilities")
    if isinstance(vulns, dict):
        for pkg_name, info in sorted(vulns.items()):
            if not isinstance(info, dict):
                continue
            sev = _SEV_MAP.get(str(info.get("severity", "moderate")).lower(), Severity.MEDIUM)
            via = info.get("via") or []
            titles = [
                v.get("title") or v.get("name") or str(v)
                for v in via
                if isinstance(v, dict)
            ]
            rule_id = f"NPM-{pkg_name}".upper()
            summary = "; ".join(titles) if titles else f"Vulnerable dependency {pkg_name}"
            findings.append(
                Finding(
                    id=f"npm-audit-{rule_id}-{rel_file}-1",
                    tool="npm-audit",
                    category=Category.SECURITY,
                    rule_id=rule_id,
                    severity=sev,
                    file=rel_file,
                    line=1,
                    message=f"{pkg_name}: {summary}",
                    code_snippet=f'"{pkg_name}"',
                )
            )
    elif isinstance(data.get("advisories"), dict):
        for adv_id, adv in data["advisories"].items():
            pkg_name = adv.get("module_name", "unknown")
            sev = _SEV_MAP.get(str(adv.get("severity", "moderate")).lower(), Severity.MEDIUM)
            rule_id = f"NPM-{adv_id}"
            findings.append(
                Finding(
                    id=f"npm-audit-{rule_id}-{rel_file}-1",
                    tool="npm-audit",
                    category=Category.SECURITY,
                    rule_id=rule_id,
                    severity=sev,
                    file=rel_file,
                    line=1,
                    message=f"{pkg_name}: {adv.get('title', 'Known npm vulnerability')}",
                    code_snippet=f'"{pkg_name}"',
                )
            )
    return list({f.id: f for f in findings}.values())


def scan(root: Path, only_file: str | None = None) -> list[Finding]:
    """Check npm lockfile vulnerabilities using `npm audit --json` when available."""
    root = Path(root).resolve()
    if only_file:
        target = resolve_target(root, only_file)
        if target.name != "package-lock.json":
            raise ToolSkipped("not a package-lock.json file")
        locks = [target]
    else:
        locks = [
            p
            for p in sorted(root.rglob("package-lock.json"))
            if not any(part in IGNORED_DIRS for part in p.relative_to(root).parts)
        ]

    if not locks:
        raise ToolSkipped("no package-lock.json found")

    npm_bin = shutil.which("npm")
    if not npm_bin:
        raise ToolSkipped("npm not installed")

    findings: list[Finding] = []
    for lock in locks:
        rel = str(lock.relative_to(root)).replace("\\", "/")
        try:
            proc = subprocess.run(
                [npm_bin, "audit", "--json"],
                cwd=lock.parent,
                capture_output=True,
                text=True,
                timeout=30,
                encoding="utf-8",
                errors="replace",
            )
        except subprocess.TimeoutExpired:
            raise RuntimeError("npm audit timed out after 30 seconds")
        if proc.stdout.strip():
            try:
                findings.extend(_parse_npm_audit_json(proc.stdout, rel))
            except json.JSONDecodeError:
                pass
    return findings
