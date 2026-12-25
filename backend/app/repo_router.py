"""K6: POST /scan-repo plus preview-only Explain and Propose fix endpoints."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app import repo_loader
from app.ai.explainer import Explanation, explain_finding
from app.ai.fixer import FixError, Proposal, propose_fix
from app.models.finding import Finding
from app.repo_snapshot import SnapshotExpired, SnapshotFileMissing, snapshot_store

router = APIRouter(tags=["repo"])


class ScanRepoRequest(BaseModel):
    repo_url: str
    exclude_tests: bool = False


class RemoteFindingRequest(BaseModel):
    remote_scan_id: str
    finding: Finding


class RemoteProposalResponse(BaseModel):
    id: int | None = None
    status: str = "preview"
    preview_only: bool = True
    repo_url: str
    commit_sha: str
    proposal: Proposal


@router.post("/scan-repo")
def scan_repo(req: ScanRepoRequest):
    # imported here because app.main imports this module
    from app import main as app_main

    try:
        url = repo_loader.parse_github_url(req.repo_url)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))  # before any git process
    try:
        folder, sha = repo_loader.clone_temp_repo(url)
    except repo_loader.CloneTimeout as e:
        raise HTTPException(status_code=504, detail=str(e))
    except repo_loader.CloneFailed as e:
        raise HTTPException(status_code=422, detail=str(e))
    except FileNotFoundError:
        raise HTTPException(status_code=500, detail="git is not installed on the server.")
    try:
        fields = {"project_path": str(folder)}
        if "exclude_tests" in app_main.ScanRequest.model_fields:  # added by H7
            fields["exclude_tests"] = req.exclude_tests
        result = app_main.scan_project(app_main.ScanRequest(**fields))
        remote_scan_id = snapshot_store.capture(folder, url, sha, result.findings)
        data = result.model_dump(mode="json")
        data["repo_url"] = url
        data["commit_sha"] = sha
        data["remote_scan_id"] = remote_scan_id
        return data
    finally:
        repo_loader.cleanup_temp_repo(folder)


@router.post("/scan-repo/explain", response_model=Explanation)
def explain_remote(req: RemoteFindingRequest):
    try:
        with snapshot_store.materialize_file(
            req.remote_scan_id, req.finding.file
        ) as (tmp_root, _snap):
            return explain_finding(req.finding, tmp_root)
    except SnapshotExpired as e:
        raise HTTPException(status_code=410, detail=str(e))
    except SnapshotFileMissing as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"AI request failed: {e}")


@router.post("/scan-repo/propose-fix", response_model=RemoteProposalResponse)
def propose_remote_fix(req: RemoteFindingRequest):
    try:
        with snapshot_store.materialize_file(
            req.remote_scan_id, req.finding.file
        ) as (tmp_root, snap):
            proposal = propose_fix(req.finding, tmp_root)
            return RemoteProposalResponse(
                repo_url=snap.repo_url,
                commit_sha=snap.commit_sha,
                proposal=proposal,
            )
    except SnapshotExpired as e:
        raise HTTPException(status_code=410, detail=str(e))
    except SnapshotFileMissing as e:
        raise HTTPException(status_code=404, detail=str(e))
    except FixError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"AI request failed: {e}")