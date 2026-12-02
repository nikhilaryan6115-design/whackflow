"""Git CLI integration helpers for WHACKFLOW."""

from __future__ import annotations

import subprocess
from pathlib import Path


class GitError(RuntimeError):
    """Raised when a Git command fails or the path is not a Git repository."""


def _run_git(repo_path: str | Path, args: list[str], check: bool = True) -> subprocess.CompletedProcess[str]:
    root = Path(repo_path).resolve()
    proc = subprocess.run(
        ["git", *args],
        cwd=str(root),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if check and proc.returncode != 0:
        raise GitError(proc.stderr.strip() or proc.stdout.strip() or f"git {' '.join(args)} failed")
    return proc


def is_git_repo(repo_path: str | Path) -> bool:
    """Return True if repo_path is inside a Git working tree."""
    try:
        proc = _run_git(repo_path, ["rev-parse", "--is-inside-work-tree"], check=False)
        return proc.returncode == 0 and proc.stdout.strip() == "true"
    except OSError:
        return False


def get_repo_root(repo_path: str | Path) -> Path:
    """Resolve the top-level Git repository root."""
    proc = _run_git(repo_path, ["rev-parse", "--show-toplevel"])
    return Path(proc.stdout.strip()).resolve()


def get_git_dir(repo_path: str | Path) -> Path:
    """Resolve the .git directory (handles worktrees and submodules)."""
    proc = _run_git(repo_path, ["rev-parse", "--git-dir"])
    git_dir = Path(proc.stdout.strip())
    if not git_dir.is_absolute():
        git_dir = (Path(repo_path).resolve() / git_dir).resolve()
    return git_dir


def get_current_branch(repo_path: str | Path) -> str | None:
    """Return the active branch name, or HEAD/None on detached/unborn state."""
    proc = _run_git(repo_path, ["symbolic-ref", "--short", "HEAD"], check=False)
    if proc.returncode == 0 and proc.stdout.strip():
        return proc.stdout.strip()
    proc2 = _run_git(repo_path, ["rev-parse", "--abbrev-ref", "HEAD"], check=False)
    if proc2.returncode == 0 and proc2.stdout.strip():
        return proc2.stdout.strip()
    return None


def get_recent_commits(repo_path: str | Path, limit: int = 10) -> list[str]:
    """Return recent one-line commit subjects if HEAD exists."""
    proc = _run_git(repo_path, ["log", f"-n{limit}", "--pretty=format:%s"], check=False)
    if proc.returncode != 0 or not proc.stdout.strip():
        return []
    return [line.strip() for line in proc.stdout.splitlines() if line.strip()]


def get_staged_diff(repo_path: str | Path) -> str:
    """Return the full staged unified diff (works even before initial commit)."""
    proc = _run_git(repo_path, ["diff", "--cached", "--unified=3", "--no-color"])
    return proc.stdout


def get_staged_numstat(repo_path: str | Path) -> list[tuple[int, int, str]]:
    """Return list of (additions, deletions, path) for staged changes."""
    proc = _run_git(repo_path, ["diff", "--cached", "--numstat"])
    results: list[tuple[int, int, str]] = []
    for line in proc.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        add_s, del_s, path = parts[0], parts[1], parts[-1]
        additions = int(add_s) if add_s.isdigit() else 0
        deletions = int(del_s) if del_s.isdigit() else 0
        results.append((additions, deletions, path))
    return results


def get_staged_name_status(repo_path: str | Path) -> dict[str, str]:
    """Return mapping of staged file path -> git status letter (A/M/D/R/C)."""
    proc = _run_git(repo_path, ["diff", "--cached", "--name-status"])
    statuses: dict[str, str] = {}
    for line in proc.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        status_code = parts[0][0].upper()
        path = parts[-1]
        if status_code in {"A", "M", "D", "R", "C", "T", "U"}:
            statuses[path] = status_code
    return statuses


def has_staged_changes(repo_path: str | Path) -> bool:
    """Return True if at least one file is staged in the index."""
    proc = _run_git(repo_path, ["diff", "--cached", "--quiet"], check=False)
    return proc.returncode == 1


def commit_with_message(repo_path: str | Path, message: str) -> str:
    """Create a real Git commit with the developer-approved message."""
    clean_message = message.strip()
    if not clean_message:
        raise GitError("Commit message cannot be empty.")
    if not has_staged_changes(repo_path):
        raise GitError("No staged changes found. Stage changes before committing.")
    proc = _run_git(repo_path, ["commit", "-m", clean_message])
    return proc.stdout.strip() or f"Committed: {clean_message}"
