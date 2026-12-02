"""Non-destructive Git hook installation and management for WHACKFLOW."""

from __future__ import annotations

import os
import shlex
import stat
import sys
from pathlib import Path

from whackflow.git_integration.git_ops import GitError, get_git_dir, get_repo_root, is_git_repo

START_MARKER = "# >>> WHACKFLOW HOOK >>>"
END_MARKER = "# <<< WHACKFLOW HOOK <<<"


def _build_hook_block(python_exe: str) -> str:
    quoted_py = shlex.quote(python_exe)
    return f"""{START_MARKER}
# Suggests a WHACKFLOW commit message in COMMIT_EDITMSG without overriding -m or silent commits.
COMMIT_MSG_FILE="$1"
COMMIT_SOURCE="${{2:-}}"
if [ -n "$COMMIT_MSG_FILE" ] && [ -z "$COMMIT_SOURCE" ]; then
  {quoted_py} -m whackflow.cli hook-prepare "$COMMIT_MSG_FILE" || true
fi
{END_MARKER}
"""


def get_hook_path(repo_path: str | Path, hook_name: str = "prepare-commit-msg") -> Path:
    """Return the path to the repository's Git hook file."""
    if not is_git_repo(repo_path):
        raise GitError(f"Not a Git repository: {repo_path}")
    git_dir = get_git_dir(repo_path)
    hooks_dir = git_dir / "hooks"
    hooks_dir.mkdir(parents=True, exist_ok=True)
    return hooks_dir / hook_name


def is_hook_installed(repo_path: str | Path, hook_name: str = "prepare-commit-msg") -> dict[str, object]:
    """Return detailed installation status for the WHACKFLOW Git hook."""
    if not is_git_repo(repo_path):
        return {"is_git_repo": False, "installed": False, "hook_path": None, "has_existing_hook": False}

    hook_path = get_hook_path(repo_path, hook_name)
    if not hook_path.exists():
        return {
            "is_git_repo": True,
            "installed": False,
            "hook_path": str(hook_path),
            "has_existing_hook": False,
        }

    content = hook_path.read_text(encoding="utf-8", errors="replace")
    installed = START_MARKER in content and END_MARKER in content
    stripped_without_block = _strip_hook_block(content).strip()
    has_other = bool(stripped_without_block and stripped_without_block != "#!/usr/bin/env sh" and stripped_without_block != "#!/bin/sh")
    return {
        "is_git_repo": True,
        "installed": installed,
        "hook_path": str(hook_path),
        "has_existing_hook": has_other,
    }


def _strip_hook_block(content: str) -> str:
    if START_MARKER not in content or END_MARKER not in content:
        return content
    before, rest = content.split(START_MARKER, 1)
    _, after = rest.split(END_MARKER, 1)
    merged = (before.rstrip() + "\n" + after.lstrip()).strip()
    return (merged + "\n") if merged else ""


def install_hook(
    repo_path: str | Path,
    hook_name: str = "prepare-commit-msg",
    python_exe: str | None = None,
) -> dict[str, object]:
    """Install WHACKFLOW hook non-destructively, preserving any existing hook logic."""
    root = get_repo_root(repo_path)
    hook_path = get_hook_path(root, hook_name)
    py_path = python_exe or sys.executable
    block = _build_hook_block(py_path)

    preserved_existing = False
    if hook_path.exists():
        existing = hook_path.read_text(encoding="utf-8", errors="replace")
        cleaned = _strip_hook_block(existing)
        if cleaned.strip():
            preserved_existing = True
            if not cleaned.lstrip().startswith("#!"):
                cleaned = "#!/usr/bin/env sh\n" + cleaned
            new_content = cleaned.rstrip() + "\n\n" + block
        else:
            new_content = "#!/usr/bin/env sh\n\n" + block
    else:
        new_content = "#!/usr/bin/env sh\nset -e\n\n" + block

    hook_path.write_text(new_content, encoding="utf-8")
    current_mode = hook_path.stat().st_mode
    hook_path.chmod(current_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    return {
        "installed": True,
        "hook_path": str(hook_path),
        "preserved_existing_hook": preserved_existing,
        "python_executable": py_path,
    }


def uninstall_hook(repo_path: str | Path, hook_name: str = "prepare-commit-msg") -> dict[str, object]:
    """Remove only the WHACKFLOW hook block, leaving any user hooks intact."""
    root = get_repo_root(repo_path)
    hook_path = get_hook_path(root, hook_name)
    if not hook_path.exists():
        return {"removed": False, "hook_path": str(hook_path), "preserved_existing_hook": False}

    existing = hook_path.read_text(encoding="utf-8", errors="replace")
    if START_MARKER not in existing:
        return {"removed": False, "hook_path": str(hook_path), "preserved_existing_hook": True}

    remainder = _strip_hook_block(existing)
    meaningful_lines = [
        line for line in remainder.splitlines()
        if line.strip() and not line.strip().startswith("#!") and line.strip() != "set -e"
    ]
    if not meaningful_lines:
        hook_path.unlink()
        return {"removed": True, "hook_path": str(hook_path), "deleted_file": True, "preserved_existing_hook": False}

    hook_path.write_text(remainder, encoding="utf-8")
    return {"removed": True, "hook_path": str(hook_path), "deleted_file": False, "preserved_existing_hook": True}
