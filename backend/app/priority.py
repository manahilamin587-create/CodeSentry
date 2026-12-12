from pydantic import BaseModel

from app.models.finding import Category, Finding, Severity

SEVERITY_POINTS = {
    Severity.HIGH: 30,
    Severity.MEDIUM: 15,
    Severity.LOW: 5,
}


class PriorityItem(BaseModel):
    finding_id: str
    file: str
    line: int
    tool: str
    rule_id: str
    severity: Severity
    category: Category
    score: int
    why: str
    owasp: str = ""


def _build_reason(finding: Finding) -> str:
    parts = [
        f"{finding.severity.value.capitalize()} severity",
        finding.category.value,
    ]
    if finding.tool == "secrets":
        parts.append("leaked secret")
    if finding.owasp:
        owasp_code = finding.owasp.split()[0]
        parts.append(f"OWASP {owasp_code}")
    return ", ".join(parts)


def rank(findings: list[Finding], limit: int = 5) -> list[PriorityItem]:
    """Rank findings deterministically using fixed severity/category/secrets rules."""
    if limit <= 0 or not findings:
        return []

    scored: list[PriorityItem] = []
    for f in findings:
        points = SEVERITY_POINTS.get(f.severity, 0)
        if f.category == Category.SECURITY:
            points += 10
        if f.tool == "secrets":
            points += 10
        scored.append(
            PriorityItem(
                finding_id=f.id,
                file=f.file,
                line=f.line,
                tool=f.tool,
                rule_id=f.rule_id,
                severity=f.severity,
                category=f.category,
                score=points,
                why=_build_reason(f),
                owasp=f.owasp,
            )
        )

    scored.sort(key=lambda item: (-item.score, item.file, item.line, item.finding_id))
    return scored[:limit]
