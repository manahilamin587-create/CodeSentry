from app.models.finding import Finding, Severity

PENALTIES = {
    Severity.HIGH: 10,
    Severity.MEDIUM: 5,
    Severity.LOW: 1,
}


def grade_for(points: int) -> str:
    """Map numeric security score (0-100) to letter grade A-F."""
    if points >= 90:
        return "A"
    if points >= 75:
        return "B"
    if points >= 60:
        return "C"
    if points >= 40:
        return "D"
    return "F"


def score(findings: list[Finding]) -> tuple[int, str]:
    """Compute (points, grade) starting from 100 and subtracting per severity."""
    deduction = sum(PENALTIES.get(f.severity, 0) for f in findings)
    points = max(0, 100 - deduction)
    return points, grade_for(points)
