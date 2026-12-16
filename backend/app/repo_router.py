"""K6: POST /scan-repo. Kept in its own router so main.py needs only two lines."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app import repo_loader

router = APIRouter(tags=["repo"])


class ScanRepoRequest(BaseModel):
    repo_url: str
    exclude_tests: bool = False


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
        data = result.model_dump(mode="json")
        data["repo_url"] = url
        data["commit_sha"] = sha
        return data
    finally:
        repo_loader.cleanup_temp_repo(folder)