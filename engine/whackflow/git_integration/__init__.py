"""Git operations and hook integration."""

from whackflow.git_integration.git_ops import (
    GitError,
    commit_with_message,
    get_current_branch,
    get_git_dir,
    get_recent_commits,
    get_repo_root,
    get_staged_diff,
    get_staged_name_status,
    get_staged_numstat,
    has_staged_changes,
    is_git_repo,
)
from whackflow.git_integration.hooks import install_hook, is_hook_installed, uninstall_hook

__all__ = [
    "GitError",
    "commit_with_message",
    "get_current_branch",
    "get_git_dir",
    "get_recent_commits",
    "get_repo_root",
    "get_staged_diff",
    "get_staged_name_status",
    "get_staged_numstat",
    "has_staged_changes",
    "install_hook",
    "is_git_repo",
    "is_hook_installed",
    "uninstall_hook",
]
