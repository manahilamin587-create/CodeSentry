"""G5: a one-page, printable proof for a fix whose tests passed.
It shows hashes, counts and names only. Never code, never the diff text, never a secret."""
import hashlib
import html
import json
import os

from app.ai.guardrails import _changed_lines
from app.audit import store

NA = "not available"
_BAD_KEYS = ("code", "diff", "snippet", "source", "output")

CSS = """
body{font-family:Segoe UI,Arial,sans-serif;max-width:760px;margin:32px auto;padding:0 20px;color:#111}
h1{margin-bottom:0} .sub{color:#555;margin-top:4px}
table{width:100%;border-collapse:collapse;margin:16px 0}
td{border:1px solid #ccc;padding:8px;vertical-align:top} td:first-child{width:34%;background:#f4f4f4;font-weight:600}
code{font-size:0.92em;word-break:break-all}
.ok{color:#0a7d4f;font-weight:700} .bad{color:#b3261e;font-weight:700}
.note{margin-top:24px;padding:12px;border:1px solid #999;background:#fafafa}
@media print{body{margin:0}}
"""


def _e(value) -> str:
    return html.escape(str(value))


def _run_line(run) -> str:
    if not isinstance(run, dict):
        return NA
    parts = [str(run.get("status", "unknown"))]
    for key in ("passed", "failed", "errors", "total"):
        v = run.get(key)
        if isinstance(v, int) and not isinstance(v, bool):
            parts.append(f"{key}: {v}")
    return ", ".join(parts)


def _verify_rows(result) -> list[tuple[str, str]]:
    if not isinstance(result, dict):
        return [("Re-scan result", NA)]
    rows = []
    for key, value in result.items():
        if any(b in key.lower() for b in _BAD_KEYS):
            continue
        if isinstance(value, (str, int, float, bool)) and len(str(value)) <= 200:
            rows.append((f"Re-scan: {key}", str(value)))
    return rows or [("Re-scan result", NA)]


def _audit_evidence(diff_hash: str):
    try:
        recs = [r for r in store.list_records() if r.get("diff_hash") == diff_hash]
    except Exception:
        return None
    if not recs:
        return None
    passed = [r for r in recs if r.get("test_result") == "pass"]
    return (passed or recs)[-1]


def build_certificate(row: dict, proposal, finding, verify_result=None) -> str:
    diff_hash = hashlib.sha256(proposal.diff.encode("utf-8")).hexdigest()
    changed = _changed_lines(proposal.original_block, proposal.fixed_block)

    try:
        test = json.loads(row.get("test_json") or "{}")
    except Exception:
        test = {}
    regression = test.get("regression")

    rows: list[tuple[str, str]] = [
        ("Project folder", _e(os.path.basename(str(row.get("project_path", "")).rstrip("/\\")))),
        ("File", _e(proposal.file)),
        ("Finding", _e(f"{finding.rule_id} ({finding.tool}), severity {finding.severity.value}")),
    ]
    owasp = getattr(finding, "owasp", None)
    if owasp:
        rows.append(("OWASP category", _e(owasp)))
    rows += [
        ("Lines changed", _e(changed)),
        ("Fix risk", _e(proposal.risk or NA)),
        ("Diff hash (SHA-256)", f"<code>{_e(diff_hash)}</code>"),
        ("Tests before the fix", _e(_run_line(test.get("before")))),
        ("Tests after the fix", _e(_run_line(test.get("after")))),
        ("Regression", '<span class="bad">yes</span>' if regression else '<span class="ok">no</span>'
         if regression is not None else NA),
    ]
    rows += [(k, _e(v)) for k, v in _verify_rows(verify_result)]

    rec = _audit_evidence(diff_hash)
    footer = ""
    if rec:
        base = os.environ.get("CODESENTRY_FRONTEND", "http://localhost:5173")
        rhash = str(rec.get("record_hash", ""))
        rows += [
            ("Audit decision", _e(rec.get("decision", NA))),
            ("Audit test result", _e(rec.get("test_result", NA))),
            ("Audit record hash", f"<code>{_e(rhash)}</code>"),
            ("Signature", "signed (HMAC)" if rec.get("signature") else "not signed (older record)"),
            ("Chain status", _e(rec.get("chain_status", NA))),
        ]
        footer = (
            f'<p>Verify this record: paste the record hash into the Verify tab, or open '
            f'<a href="{_e(base)}/?verify={_e(rhash)}">{_e(base)}/?verify={_e(rhash[:12])}...</a></p>'
        )
    else:
        rows.append(("Audit record", NA))

    body = "".join(f"<tr><td>{_e(k)}</td><td>{v}</td></tr>" for k, v in rows)
    return (
        "<!doctype html><html><head><meta charset='utf-8'><title>CodeSentry fix certificate</title>"
        f"<style>{CSS}</style></head><body>"
        "<h1>CodeSentry fix certificate</h1>"
        "<p class='sub'>AI finds. The developer approves. Tests verify. Blockchain records.</p>"
        f"<table>{body}</table>{footer}"
        "<div class='note'>This certificate states that the tests passed and the decision was "
        "recorded. It does not prove the fix is correct in every case. It contains hashes, counts "
        "and names only, no source code.</div>"
        "</body></html>"
    )
