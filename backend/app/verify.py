from pathlib import Path

from pydantic import BaseModel

from app.ai.fixer import Proposal
from app.models.finding import Finding


class VerifyResult(BaseModel):
    checked: bool
    resolved: bool | None
    still_reported: list[Finding] = []
    other_findings_in_changed_lines: list[Finding] = []
    message: str


def verify_fix(root: Path, finding: Finding, proposal: Proposal, scanners: dict) -> VerifyResult:
    scan = scanners.get(finding.tool)
    if scan is None:
        return VerifyResult(
            checked=False,
            resolved=None,
            message=(
                f"Findings from '{finding.tool}' cannot be re-checked automatically. "
                "Review the change yourself."
            ),
        )
    try:
        after = scan(root)
    except Exception as e:
        return VerifyResult(checked=False, resolved=None, message=f"Re-scan failed: {e}")

    # the lines the changed block now occupies
    new_end = proposal.start_line + len(proposal.fixed_block.splitlines()) - 1
    in_block = [
        f for f in after
        if f.file == finding.file and proposal.start_line <= f.line <= max(new_end, proposal.start_line)
    ]
    def is_original(f):
        return f.rule_id == finding.rule_id and f.message == finding.message

    still = [f for f in in_block if is_original(f)]
    others = [f for f in in_block if not is_original(f)]

    if still:
        message = "The original finding is still reported after the fix."
    else:
        message = "The original finding is gone after the fix."
    if others:
        message += (
            f" {len(others)} other finding(s) are reported in the changed lines "
            "(they may have existed before the fix)."
        )
    return VerifyResult(
        checked=True,
        resolved=not still,
        still_reported=still,
        other_findings_in_changed_lines=others,
        message=message,
    )