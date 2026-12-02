"""Local FastAPI HTTP service for VS Code extension communication."""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from whackflow import __version__
from whackflow.classifier.service import CommitClassifierService
from whackflow.config import append_history, load_config, load_history, save_config
from whackflow.git_integration.git_ops import (
    GitError,
    commit_with_message,
    get_current_branch,
    get_staged_numstat,
    has_staged_changes,
    is_git_repo,
)
from whackflow.git_integration.hooks import install_hook, is_hook_installed, uninstall_hook
from whackflow.models import HistoryEntry, PREFIX_DEFINITIONS, WhackflowConfig
from whackflow.readme_generator.generator import ReadmeGeneratorService
from whackflow.repository_analyzer.analyzer import RepositoryAnalyzer

app = FastAPI(title="WHACKFLOW Intelligence Engine", version=__version__)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_origin_regex=r"^(chrome-extension://.*|http://(localhost|127\.0\.0\.1)(:\d+)?|https://github\.com)$",
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

_classifier = CommitClassifierService()
_analyzer = RepositoryAnalyzer()
_readme_gen = ReadmeGeneratorService()


class ClassifyRequest(BaseModel):
    repo_path: str | None = None
    raw_diff: str | None = None
    override_provider: str | None = None


class CommitExecuteRequest(BaseModel):
    repo_path: str
    message: str


class AnalyzeRepoRequest(BaseModel):
    repo_path: str
    problem_statement: str | None = None


class GenerateReadmeRequest(BaseModel):
    repo_path: str
    problem_statement: str | None = None
    preserve_existing: bool = True


class ApplyReadmeRequest(BaseModel):
    repo_path: str
    markdown: str
    output_path: str | None = None


class ConfigUpdateRequest(BaseModel):
    repo_path: str
    config: WhackflowConfig


class HookRequest(BaseModel):
    repo_path: str
    python_exe: str | None = None


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "version": __version__,
        "prefixes": {k.value: v for k, v in PREFIX_DEFINITIONS.items()},
    }


@app.get("/status")
def repo_status(repo_path: str) -> dict[str, Any]:
    root = Path(repo_path).resolve()
    if not root.exists():
        raise HTTPException(status_code=404, detail=f"Path not found: {repo_path}")
    git_ok = is_git_repo(root)
    staged = get_staged_numstat(root) if git_ok else []
    branch = get_current_branch(root) if git_ok else None
    hook = is_hook_installed(root) if git_ok else {"installed": False, "is_git_repo": False}
    cfg = load_config(root)
    return {
        "repo_path": str(root),
        "is_git_repo": git_ok,
        "branch": branch,
        "staged_count": len(staged),
        "has_staged_changes": has_staged_changes(root) if git_ok else False,
        "hook": hook,
        "provider": cfg.ai.provider.value,
        "model": cfg.ai.model,
    }


@app.post("/classify")
def classify_diff(req: ClassifyRequest) -> dict[str, Any]:
    try:
        if req.raw_diff is not None:
            result = _classifier.classify_raw_diff(req.raw_diff)
        elif req.repo_path:
            if not is_git_repo(req.repo_path):
                raise HTTPException(status_code=400, detail="Workspace is not a Git repository.")
            result = _classifier.classify_repo(
                req.repo_path, override_provider=req.override_provider
            )
            if result.files_analyzed:
                append_history(
                    req.repo_path,
                    HistoryEntry(
                        id=str(uuid.uuid4())[:8],
                        kind="commit_analysis",
                        summary=result.message,
                        detail={
                            "prefix": result.prefix.value,
                            "confidence": result.confidence,
                            "source": result.source,
                            "files": len(result.files_analyzed),
                        },
                    ),
                )
        else:
            raise HTTPException(status_code=400, detail="Provide either repo_path or raw_diff.")
        return result.model_dump(mode="json")
    except GitError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/commit")
def execute_commit(req: CommitExecuteRequest) -> dict[str, Any]:
    try:
        output = commit_with_message(req.repo_path, req.message)
        append_history(
            req.repo_path,
            HistoryEntry(
                id=str(uuid.uuid4())[:8],
                kind="commit_executed",
                summary=req.message.strip(),
                detail={"git_output": output},
            ),
        )
        return {"committed": True, "message": req.message.strip(), "output": output}
    except GitError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/analyze-repo")
def analyze_repo(req: AnalyzeRepoRequest) -> dict[str, Any]:
    root = Path(req.repo_path).resolve()
    if not root.is_dir():
        raise HTTPException(status_code=404, detail=f"Directory not found: {req.repo_path}")
    analysis = _analyzer.analyze(root, problem_statement=req.problem_statement)
    return analysis.model_dump(mode="json")


@app.post("/generate-readme")
def generate_readme(req: GenerateReadmeRequest) -> dict[str, Any]:
    root = Path(req.repo_path).resolve()
    if not root.is_dir():
        raise HTTPException(status_code=404, detail=f"Directory not found: {req.repo_path}")
    result = _readme_gen.generate(
        root,
        problem_statement=req.problem_statement,
        preserve_existing=req.preserve_existing,
    )
    append_history(
        root,
        HistoryEntry(
            id=str(uuid.uuid4())[:8],
            kind="readme_generated",
            summary=f"Generated {result.category.value} README ({'changes' if result.has_changes else 'no changes'})",
            detail={
                "category": result.category.value,
                "preserved": result.preserved_elements,
                "source": result.source,
            },
        ),
    )
    return result.model_dump(mode="json")


@app.post("/apply-readme")
def apply_readme(req: ApplyReadmeRequest) -> dict[str, Any]:
    root = Path(req.repo_path).resolve()
    cfg = load_config(root)
    out_path = req.output_path or cfg.readme.output_path
    try:
        written = _readme_gen.apply_readme(root, req.markdown, output_path=out_path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    append_history(
        root,
        HistoryEntry(
            id=str(uuid.uuid4())[:8],
            kind="readme_applied",
            summary=f"Approved and updated {out_path}",
            detail={"path": str(written)},
        ),
    )
    return {"applied": True, "path": str(written)}


@app.get("/config")
def get_config(repo_path: str) -> dict[str, Any]:
    cfg = load_config(repo_path)
    return cfg.model_dump(mode="json")


@app.post("/config")
def update_config(req: ConfigUpdateRequest) -> dict[str, Any]:
    path = save_config(req.repo_path, req.config)
    return {"saved": True, "path": str(path), "config": req.config.model_dump(mode="json")}


@app.post("/init-config")
def init_config(req: AnalyzeRepoRequest) -> dict[str, Any]:
    root = Path(req.repo_path).resolve()
    if not root.is_dir():
        raise HTTPException(status_code=404, detail=f"Directory not found: {req.repo_path}")
    analysis = _analyzer.analyze(root, problem_statement=req.problem_statement)
    cfg = load_config(root)
    if not cfg.project_name:
        cfg.project_name = analysis.repo_name
    if req.problem_statement:
        cfg.problem_statement = req.problem_statement
    path = save_config(root, cfg)
    return {"initialized": True, "path": str(path), "config": cfg.model_dump(mode="json")}


@app.get("/history")
def get_history(repo_path: str, limit: int = 30) -> dict[str, Any]:
    entries = load_history(repo_path, limit=limit)
    return {"entries": [e.model_dump(mode="json") for e in entries]}


@app.get("/hooks/status")
def hooks_status(repo_path: str) -> dict[str, Any]:
    return is_hook_installed(repo_path)


@app.post("/hooks/install")
def hooks_install(req: HookRequest) -> dict[str, Any]:
    try:
        return install_hook(req.repo_path, python_exe=req.python_exe)
    except GitError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/hooks/uninstall")
def hooks_uninstall(req: HookRequest) -> dict[str, Any]:
    try:
        return uninstall_hook(req.repo_path)
    except GitError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def run_server(host: str = "127.0.0.1", port: int = 8765) -> None:
    """Start the local FastAPI server."""
    uvicorn.run(app, host=host, port=port, log_level="warning")
