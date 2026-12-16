from app.parser.project_parser import (
    IGNORED_DIRS,
    ProjectInfo,
    find_js_files,
    find_python_files,
    is_ignored_path,
    load_ignore_patterns,
    parse_project,
)
from app.scanners.base import ToolSkipped, normalize_path
from app.scanners.dedupe import dedupe_findings
from app.scanners.owasp import apply_owasp
from app.scoring import score
from app.priority import PriorityItem, rank
from app.history import HistoryEntry, get_history, record_scan

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib
import os

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.ai.applier import ApplyError, apply_proposal, rollback_proposal
from app.ai.explainer import Explanation, explain_finding
from app.ai.fixer import FixError, Proposal, propose_fix
from app.ai.metrics_store import ModelMetrics, get_model_metrics, record_ai_run
from app.certificate import build_certificate
from app.gitops import GitError, commit_fix
from app.ai.reviewer import ReviewError, review_file
from app.verify import VerifyResult, verify_fix
from app.db import (
    get_proposal,
    init_db,
    save_baseline,
    save_proposal,
    set_status,
    set_test_result,
)
from app.models.finding import Finding
from app.runner.test_runner import RunResult, run_tests
from app.scanners import (
    bandit_scanner,
    eslint_scanner,
    mypy_scanner,
    npm_audit_scanner,
    pip_audit_scanner,
    ruff_scanner,
    secrets_scanner,
)

app = FastAPI(title="CodeSentry", version="0.1.0")
init_db()
from app.audit.router import router as audit_router
from app.audit import service as audit_service
from app.audit.record import AuditRecord
from app.report import router as report_router
from app.repo_router import router as repo_router

app.include_router(audit_router)
app.include_router(report_router)
app.include_router(repo_router)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

SCANNERS = {
    "bandit": bandit_scanner.scan,
    "ruff": ruff_scanner.scan,
    "mypy": mypy_scanner.scan,
    "pip-audit": pip_audit_scanner.scan,
    "secrets": secrets_scanner.scan,
    "eslint": eslint_scanner.scan,
    "npm-audit": npm_audit_scanner.scan,
}

def resolve_project(raw: str) -> Path:
    root = normalize_path(raw)
    if not root.exists():
        raise HTTPException(status_code=400, detail=f"Folder does not exist: {root}")
    if root.is_file():
        raise HTTPException(status_code=400, detail=f"That path is a file, not a folder: {root}")
    try:
        has_supported = bool(find_python_files(root) or find_js_files(root))
    except PermissionError:
        raise HTTPException(status_code=403, detail=f"No permission to read: {root}")
    if not has_supported:
        raise HTTPException(
            status_code=400,
            detail=f"No Python files (or JS/TS files) found in: {root}",
        )
    return root

class BrowseResponse(BaseModel):
    path: str
    parent: str | None
    folders: list[str]
    has_python: bool


@app.get("/browse", response_model=BrowseResponse)
def browse(path: str = ""):
    """List the subfolders of a folder (local use only), for the Browse button."""
    base = normalize_path(path) if path.strip() else Path.home()
    if not base.exists() or not base.is_dir():
        raise HTTPException(status_code=400, detail=f"Not a folder: {base}")
    folders: list[str] = []
    try:
        for p in base.iterdir():
            try:
                if p.is_dir() and not p.name.startswith(".") and p.name not in IGNORED_DIRS:
                    folders.append(p.name)
            except OSError:
                continue  # skip anything we cannot inspect
    except PermissionError:
        raise HTTPException(status_code=403, detail=f"No permission to read: {base}")
    parent = str(base.parent) if base.parent != base else None
    return BrowseResponse(
        path=str(base),
        parent=parent,
        folders=sorted(folders, key=str.lower),
        has_python=any(base.glob("*.py")),
    )

class ScanRequest(BaseModel):
    project_path: str
    exclude_tests: bool = False


class ToolStatus(BaseModel):
    status: str  # "ran", "skipped" or "failed"
    reason: str = ""
    findings: int = 0


class ScanResponse(BaseModel):
    project: ProjectInfo
    findings: list[Finding]
    tool_errors: dict[str, str]
    tool_status: dict[str, ToolStatus] = {}
    files_scanned: int = 0
    scanned_path: str = ""
    skipped_files: dict[str, str] = {}
    security_score: int = 100
    grade: str = "A"
    fix_first: list[PriorityItem] = []


class ExplainRequest(BaseModel):
    project_path: str
    finding: Finding


class ProposalRecord(BaseModel):
    id: int
    status: str
    proposal: Proposal


class DecisionResponse(BaseModel):
    id: int
    status: str
    message: str


class TestReport(BaseModel):
    status: str
    before: RunResult | None
    after: RunResult
    regression: bool
    message: str

class GitResult(BaseModel):
    branch: str
    commit: str
    previous_branch: str
    message: str

@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/scan", response_model=ScanResponse)
def scan_project(req: ScanRequest):
    root = resolve_project(req.project_path)

    ignore_patterns = load_ignore_patterns(root)
    project = parse_project(root, exclude_tests=req.exclude_tests)

    findings: list[Finding] = []
    tool_errors: dict[str, str] = {}
    tool_status: dict[str, ToolStatus] = {}

    if SCANNERS:
        with ThreadPoolExecutor(max_workers=len(SCANNERS)) as pool:
            futures = {name: pool.submit(scan, root) for name, scan in SCANNERS.items()}
            for name in SCANNERS:
                try:
                    found = [
                        f
                        for f in futures[name].result()
                        if not is_ignored_path(
                            f.file, ignore_patterns, exclude_tests=req.exclude_tests
                        )
                    ]
                    findings.extend(found)
                    tool_status[name] = ToolStatus(status="ran", findings=len(found))
                except ToolSkipped as e:
                    tool_status[name] = ToolStatus(status="skipped", reason=str(e))
                except Exception as e:  # one broken tool must not stop the others
                    tool_errors[name] = str(e)
                    tool_status[name] = ToolStatus(status="failed", reason=str(e))

    unique = {f.id: f for f in findings}
    ordered = apply_owasp(dedupe_findings(list(unique.values())))
    points, grade = score(ordered)
    try:
        record_scan(str(root), points, grade, len(ordered))
    except Exception as e:
        print(f"[history] could not record scan: {e}")
    skipped = {f.path: f.skipped for f in project.files if f.skipped}
    return ScanResponse(
        project=project,
        findings=ordered,
        tool_errors=tool_errors,
        tool_status=tool_status,
        files_scanned=len(project.files),
        scanned_path=str(root),
        skipped_files=skipped,
        security_score=points,
        grade=grade,
        fix_first=rank(ordered, limit=5),
    )


@app.get("/history", response_model=list[HistoryEntry])
def scan_history(project_path: str = "", limit: int = 10):
    """Return recent scan scores and grades for a project in chronological order."""
    if not project_path.strip():
        return []
    key = str(normalize_path(project_path))
    return get_history(key, limit=limit)

@app.post("/explain", response_model=Explanation)
def explain(req: ExplainRequest):
    root = resolve_project(req.project_path)
    try:
        return explain_finding(req.finding, root)
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"AI request failed: {e}")


def _load(proposal_id: int):
    row = get_proposal(proposal_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Proposal not found")
    return row, Proposal.model_validate_json(row["proposal_json"])

_AUDIT_TEST_RESULT = {"passed": "pass", "failed": "fail", "no_tests": "no-tests"}


def _audit(proposal: Proposal, decision: str, test_result: str = "not-run") -> None:
    """Write the decision to the audit trail. A problem here never blocks the developer."""
    try:
        audit_service.create(
            AuditRecord(
                finding_id=proposal.finding_id,
                file=proposal.file,
                diff_hash=hashlib.sha256(proposal.diff.encode("utf-8")).hexdigest(),
                test_result=test_result,
                decision=decision,
                approver=os.getenv("CODESENTRY_APPROVER", "developer"),
            )
        )
    except Exception as e:
        print(f"[audit] could not record the {decision} decision: {e}")
@app.post("/propose-fix", response_model=ProposalRecord)
def propose(req: ExplainRequest):
    root = resolve_project(req.project_path)
    try:
        proposal = propose_fix(req.finding, root)
    except FixError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"AI request failed: {e}")

    proposal_id = save_proposal(
        str(root), req.finding.model_dump_json(), proposal.model_dump_json()
    )
    return ProposalRecord(id=proposal_id, status="pending", proposal=proposal)


@app.get("/proposals/{proposal_id}", response_model=ProposalRecord)
def read_proposal(proposal_id: int):
    row, proposal = _load(proposal_id)
    return ProposalRecord(id=row["id"], status=row["status"], proposal=proposal)


@app.post("/proposals/{proposal_id}/reject", response_model=DecisionResponse)
def reject(proposal_id: int):
    row, proposal = _load(proposal_id)
    if row["status"] != "pending":
        raise HTTPException(status_code=409, detail=f"Proposal is already {row['status']}.")
    set_status(proposal_id, "rejected")
    _audit(proposal, "rejected")
    return DecisionResponse(
        id=proposal_id, status="rejected", message="Fix rejected. No files were changed."
    )


@app.post("/proposals/{proposal_id}/approve", response_model=DecisionResponse)
def approve(proposal_id: int):
    row, proposal = _load(proposal_id)
    if row["status"] != "pending":
        raise HTTPException(status_code=409, detail=f"Proposal is already {row['status']}.")
    baseline = run_tests(row["project_path"])  # tests BEFORE the change
    try:
        original = apply_proposal(proposal, Path(row["project_path"]))
    except ApplyError as e:
        raise HTTPException(status_code=409, detail=str(e))
    save_baseline(proposal_id, baseline.model_dump_json())
    set_status(proposal_id, "applied", original_source=original)
    _audit(proposal, "approved")
    return DecisionResponse(
        id=proposal_id,
        status="applied",
        message="Fix approved and applied. Tests have not been run after the change yet.",
    )


@app.post("/proposals/{proposal_id}/test", response_model=TestReport)
def test_proposal(proposal_id: int):
    row, proposal = _load(proposal_id)
    if row["status"] not in ("applied", "tested-pass", "tested-fail"):
        raise HTTPException(
            status_code=409,
            detail=f"Tests can only run after a fix is applied. Status is {row['status']}.",
        )
    before = (
        RunResult.model_validate_json(row["baseline_json"])
        if row.get("baseline_json")
        else None
    )
    after = run_tests(row["project_path"])

    regression = (
        before is not None
        and before.status == "passed"
        and after.status in ("failed", "error", "timeout")
    )
    if after.status == "passed":
        status, message = "tested-pass", "Tests pass after the fix."
    elif after.status == "no_tests":
        status = "applied"
        message = "No tests found. The fix is applied but NOT verified by tests."
    else:
        status = "tested-fail"
        if regression:
            message = "Tests passed before the fix and fail after it. This fix caused a regression. Roll it back."
        elif before is not None and before.status != "passed":
            message = "Tests also did not pass before the fix, so the failure may not come from this fix."
        else:
            message = "Tests fail after the fix."

    report = TestReport(
        status=status, before=before, after=after, regression=regression, message=message
    )
    set_test_result(proposal_id, status, report.model_dump_json())
    if status in ("tested-pass", "tested-fail"):
        try:
            record_ai_run(
                task="propose-fix",
                model=proposal.model or os.getenv("LLM_MODEL") or "unknown",
                outcome=status,
            )
        except Exception as e:
            print(f"[ai-metrics] could not record test outcome: {e}")
    _audit(proposal, "approved", _AUDIT_TEST_RESULT.get(after.status, "error"))
    return report

@app.post("/proposals/{proposal_id}/rollback", response_model=DecisionResponse)
def rollback(proposal_id: int):
    row, proposal = _load(proposal_id)
    if row["status"] not in ("applied", "tested-pass", "tested-fail"):
        raise HTTPException(
            status_code=409,
            detail=f"Only an applied fix can be rolled back. Status is {row['status']}.",
        )
    if row.get("original_source") is None:
        raise HTTPException(status_code=409, detail="No saved original to restore.")
    try:
        rollback_proposal(proposal, Path(row["project_path"]), row["original_source"])
    except ApplyError as e:
        raise HTTPException(status_code=409, detail=str(e))
    set_status(proposal_id, "rolled-back")
    _audit(proposal, "rolled-back")
    return DecisionResponse(
        id=proposal_id,
        status="rolled-back",
        message="Fix rolled back. The original file was restored.",
    )

@app.post("/proposals/{proposal_id}/commit", response_model=GitResult)
def commit(proposal_id: int):
    row, proposal = _load(proposal_id)
    if row["status"] not in ("applied", "tested-pass"):
        raise HTTPException(
            status_code=409,
            detail=f"Only an applied fix that did not fail its tests can be committed. Status is {row['status']}.",
        )
    note = " ".join(proposal.note.split())
    try:
        info = commit_fix(
            Path(row["project_path"]), proposal.file, proposal_id, f"CodeSentry: {note}"
        )
    except GitError as e:
        raise HTTPException(status_code=409, detail=str(e))
    return GitResult(
        **info,
        message=(
            f"Committed {info['commit']} on branch {info['branch']}. "
            f"To go back, run: git checkout {info['previous_branch']}"
        ),
    )

@app.post("/proposals/{proposal_id}/verify", response_model=VerifyResult)
def verify(proposal_id: int):
    row, proposal = _load(proposal_id)
    if row["status"] not in ("applied", "tested-pass", "tested-fail"):
        raise HTTPException(
            status_code=409,
            detail=f"Only an applied fix can be verified. Status is {row['status']}.",
        )
    finding = Finding.model_validate_json(row["finding_json"])
    return verify_fix(Path(row["project_path"]), finding, proposal, SCANNERS)

@app.get("/proposals/{proposal_id}/certificate", response_class=HTMLResponse)
def certificate(proposal_id: int):
    row, proposal = _load(proposal_id)
    if row["status"] != "tested-pass":
        raise HTTPException(
            status_code=409, detail="A certificate is issued only after the tests pass."
        )
    finding = Finding.model_validate_json(row["finding_json"])
    try:
        verify_result = verify_fix(
            Path(row["project_path"]), finding, proposal, SCANNERS
        ).model_dump()
    except Exception:
        verify_result = None
    return HTMLResponse(build_certificate(row, proposal, finding, verify_result))


class ReviewRequest(BaseModel):
    project_path: str
    file: str
    known_findings: list[Finding] = []


@app.get("/ai/metrics", response_model=list[ModelMetrics])
def ai_metrics():
    """Return live per-model latency, token, guardrail, and test telemetry (H8)."""
    return get_model_metrics()


@app.post("/ai-review", response_model=list[Finding])
def ai_review(req: ReviewRequest):
    root = resolve_project(req.project_path)
    try:
        return apply_owasp(review_file(root, req.file, req.known_findings))
    except ReviewError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"AI request failed: {e}")