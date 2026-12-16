"""F9: one-page security report (score, OWASP categories, fixes, audit status).

GET /report?project_path=...            shows the page (use the browser's Print > Save as PDF)
GET /report?project_path=...&download=1 downloads it as codesentry_security_report.html

The report holds counts, ids, hashes and statuses only: no code, no diff, no secret, no key.
"""
import html
import json
from collections import Counter
from datetime import datetime, timezone

from fastapi import APIRouter
from fastapi.responses import HTMLResponse, Response

from app.audit import service as audit_service
from app import sarif
from app.db import _db

router = APIRouter(tags=["report"])

SEVERITY_ORDER = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}


def _sev(finding) -> str:
    return str(getattr(finding.severity, "value", finding.severity))


def _fixes(scanned_path: str) -> list[dict]:
    """Every fix proposal made for this project, with its current status."""
    try:
        with _db() as conn:
            rows = conn.execute(
                "SELECT id, finding_json, proposal_json, status, decided_at "
                "FROM proposals WHERE project_path = ? ORDER BY id",
                (scanned_path,),
            ).fetchall()
    except Exception:
        return []
    out = []
    for r in rows:
        try:
            finding = json.loads(r["finding_json"])
            proposal = json.loads(r["proposal_json"])
        except ValueError:
            continue
        out.append({
            "id": r["id"],
            "finding_id": finding.get("id", ""),
            "file": proposal.get("file") or finding.get("file", ""),
            "status": r["status"],
            "decided_at": r["decided_at"] or "",
        })
    return out


def _audit_summary() -> dict:
    try:
        rep = audit_service.verify_all()
    except Exception as e:  # the report must still open if the chain is down
        return {"available": False, "message": f"Audit check not available: {e}"}
    statuses = Counter(i.status for i in rep.results)
    return {
        "available": True,
        "ok": rep.ok,
        "status": rep.status,
        "message": rep.message,
        "checked": rep.checked,
        "database_count": rep.database_count,
        "chain_count": rep.chain_count,
        "statuses": dict(statuses),
        "bad_records": rep.mismatches,
    }


def _run_scan(project_path: str, exclude_tests: bool = False):
    # imported here because app.main imports this module
    from app.main import ScanRequest, scan_project

    fields = {"project_path": project_path}
    if "exclude_tests" in ScanRequest.model_fields:  # added by H7
        fields["exclude_tests"] = exclude_tests
    return scan_project(ScanRequest(**fields))


def gather(project_path: str, exclude_tests: bool = False) -> dict:
    scan = _run_scan(project_path, exclude_tests)
    findings = list(scan.findings)
    top = sorted(findings, key=lambda f: (SEVERITY_ORDER.get(_sev(f), 9), f.file, f.line))[:10]
    return {
        "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "project": scan.scanned_path,
        "files_scanned": scan.files_scanned,
        "score": scan.security_score,
        "grade": scan.grade,
        "total": len(findings),
        "by_severity": dict(Counter(_sev(f) for f in findings)),
        "by_owasp": dict(Counter((f.owasp or "Not mapped") for f in findings)),
        "top": [
            {
                "severity": _sev(f), "where": f"{f.file}:{f.line}", "tool": f.tool,
                "owasp": f.owasp or "", "message": f.message[:140],
            }
            for f in top
        ],
        "fixes": _fixes(scan.scanned_path),
        "audit": _audit_summary(),
    }


GRADE_COLOR = {"A": "#0a8f5b", "B": "#4a9a1f", "C": "#b58400", "D": "#c4600a", "F": "#c62828"}


def _e(value) -> str:
    return html.escape(str(value))


def _rows(pairs, empty: str) -> str:
    if not pairs:
        return f'<tr><td colspan="4" class="muted">{_e(empty)}</td></tr>'
    return "".join(pairs)


def render_report(d: dict) -> str:
    grade = d["grade"]
    sev = d["by_severity"]
    owasp_rows = [
        f"<tr><td>{_e(k)}</td><td>{v}</td></tr>"
        for k, v in sorted(d["by_owasp"].items(), key=lambda kv: -kv[1])
    ]
    top_rows = [
        f'<tr><td class="sev {_e(t["severity"])}">{_e(t["severity"])}</td>'
        f'<td>{_e(t["where"])}</td><td>{_e(t["owasp"] or "-")}</td><td>{_e(t["message"])}</td></tr>'
        for t in d["top"]
    ]
    fix_rows = [
        f'<tr><td>#{f["id"]}</td><td>{_e(f["finding_id"])}</td><td>{_e(f["file"])}</td>'
        f'<td>{_e(f["status"])}</td></tr>'
        for f in d["fixes"]
    ]
    a = d["audit"]
    if not a.get("available"):
        audit_html = f'<p class="bad">{_e(a.get("message", "Audit check not available."))}</p>'
    else:
        line = "All records verified" if a["ok"] else a["message"]
        css = "good" if a["ok"] else "bad"
        audit_html = (
            f'<p class="{css}"><b>Audit chain: {a["checked"]} records. {_e(line)}</b></p>'
            f'<p class="muted">Database {a["database_count"]}, chain {a["chain_count"]}. '
            f'Statuses: {_e(a["statuses"])}'
            f'{(" Affected records: " + _e(a["bad_records"])) if a["bad_records"] else ""}</p>'
        )
    passed = sum(1 for f in d["fixes"] if f["status"] == "tested-pass")
    failed = sum(1 for f in d["fixes"] if f["status"] == "tested-fail")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>CodeSentry security report</title>
<style>
  body {{ font-family: Segoe UI, Arial, sans-serif; max-width: 900px; margin: 24px auto; padding: 0 16px; color: #111; }}
  h1 {{ margin-bottom: 0; }} h2 {{ margin-top: 28px; border-bottom: 1px solid #ccc; padding-bottom: 4px; }}
  .muted {{ color: #555; font-size: 13px; }} .good {{ color: #0a8f5b; }} .bad {{ color: #c62828; }}
  .grade {{ display: inline-block; width: 84px; height: 84px; line-height: 84px; text-align: center;
            border-radius: 50%; font-size: 42px; font-weight: 700; color: #fff; background: {GRADE_COLOR.get(grade, "#555")}; }}
  .top {{ display: flex; gap: 20px; align-items: center; }}
  table {{ border-collapse: collapse; width: 100%; font-size: 14px; }}
  th, td {{ border: 1px solid #ddd; padding: 6px 8px; text-align: left; vertical-align: top; }}
  th {{ background: #f3f3f3; }} .sev.HIGH {{ color: #c62828; font-weight: 700; }} .sev.MEDIUM {{ color: #b58400; font-weight: 700; }}
  @media print {{ body {{ margin: 0; max-width: none; }} h2 {{ break-after: avoid; }} tr {{ break-inside: avoid; }} }}
</style></head><body>
<h1>CodeSentry security report</h1>
<p class="muted">Project: {_e(d["project"])} &middot; {d["files_scanned"]} Python files scanned &middot; generated {_e(d["generated"])} (UTC)</p>

<div class="top"><div class="grade">{_e(grade)}</div>
<div><b>Security score: {d["score"]} / 100</b><br>
{d["total"]} findings: {sev.get("HIGH", 0)} high, {sev.get("MEDIUM", 0)} medium, {sev.get("LOW", 0)} low</div></div>

<h2>Findings by OWASP category</h2>
<table><tr><th>Category</th><th>Findings</th></tr>{_rows(owasp_rows, "No findings.")}</table>

<h2>Most serious findings</h2>
<table><tr><th>Severity</th><th>Where</th><th>OWASP</th><th>What</th></tr>{_rows(top_rows, "No findings.")}</table>

<h2>Fixes</h2>
<p class="muted">{len(d["fixes"])} fix proposals for this project: {passed} tested-pass, {failed} tested-fail. Nothing is changed without approval.</p>
<table><tr><th>#</th><th>Finding</th><th>File</th><th>Status</th></tr>{_rows(fix_rows, "No fixes proposed yet.")}</table>

<h2>Audit trail</h2>
{audit_html}
<p class="muted">This report contains counts, ids and statuses only. It has no source code, no diffs, no secrets and no signing key.</p>
</body></html>"""


@router.get("/report", response_class=HTMLResponse)
def security_report(project_path: str, download: bool = False, exclude_tests: bool = False):
    page = render_report(gather(project_path, exclude_tests))
    headers = {}
    if download:
        headers["Content-Disposition"] = 'attachment; filename="codesentry_security_report.html"'
    return HTMLResponse(page, headers=headers)



@router.get("/report/sarif")
def sarif_report(project_path: str, exclude_tests: bool = False):
    scan = _run_scan(project_path, exclude_tests)
    doc = sarif.findings_to_sarif(project_path, list(scan.findings))
    return Response(
        content=json.dumps(doc, indent=2),
        media_type="application/sarif+json",
        headers={"Content-Disposition": 'attachment; filename="codesentry.sarif.json"'},
    )