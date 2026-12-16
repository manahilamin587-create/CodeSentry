from app.models.finding import Finding, Severity

SEVERITY_RANK = {Severity.LOW: 0, Severity.MEDIUM: 1, Severity.HIGH: 2}
TOOL_ORDER = {
    "bandit": 0,
    "ruff": 1,
    "mypy": 2,
    "pip-audit": 3,
    "secrets": 4,
    "eslint": 5,
    "npm-audit": 6,
}


def dedupe_findings(findings: list[Finding]) -> list[Finding]:
    """One finding per file, line and category.

    The most serious one is kept; the others are named in its details.
    """
    groups: dict[tuple[str, int, str], list[Finding]] = {}
    for f in findings:
        groups.setdefault((f.file, f.line, f.category.value), []).append(f)

    result: list[Finding] = []
    for group in groups.values():
        group.sort(
            key=lambda f: (-SEVERITY_RANK[f.severity], TOOL_ORDER.get(f.tool, 9), f.id)
        )
        main, others = group[0], group[1:]
        if others:
            also = "; ".join(f"{o.tool} {o.rule_id}" for o in others)
            note = f"Also reported by: {also}."
            main = main.model_copy(update={"details": f"{main.details} {note}".strip()})
        result.append(main)
    return sorted(result, key=lambda f: (f.file, f.line, f.id))
    