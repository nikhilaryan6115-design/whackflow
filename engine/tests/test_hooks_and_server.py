"""Tests for non-destructive Git hooks, CLI commands, and FastAPI endpoints."""

from __future__ import annotations

import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

from whackflow.git_integration.hooks import install_hook, is_hook_installed, uninstall_hook
from whackflow.server import app


def _make_repo(tmp_path: Path) -> Path:
    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "dev@whackflow.dev"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.name", "WHACKFLOW Dev"], cwd=tmp_path, check=True)
    return tmp_path


def test_non_destructive_hook_install_and_uninstall(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    hook_path = repo / ".git" / "hooks" / "prepare-commit-msg"
    hook_path.parent.mkdir(parents=True, exist_ok=True)
    custom_hook = "#!/usr/bin/env sh\necho 'custom hook running'\n"
    hook_path.write_text(custom_hook, encoding="utf-8")

    res = install_hook(repo)
    assert res["installed"] is True
    assert res["preserved_existing_hook"] is True

    installed_text = hook_path.read_text(encoding="utf-8")
    assert "echo 'custom hook running'" in installed_text
    assert "# >>> WHACKFLOW HOOK >>>" in installed_text
    assert is_hook_installed(repo)["installed"] is True

    un_res = uninstall_hook(repo)
    assert un_res["removed"] is True
    assert un_res["preserved_existing_hook"] is True
    remaining = hook_path.read_text(encoding="utf-8")
    assert "echo 'custom hook running'" in remaining
    assert "# >>> WHACKFLOW HOOK >>>" not in remaining


def test_fastapi_endpoints_end_to_end(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    (repo / "pyproject.toml").write_text(
        '[project]\nname = "cli-helper"\ndependencies = ["click"]\n[project.scripts]\nmytool = "cli:main"\n',
        encoding="utf-8",
    )
    (repo / "cli.py").write_text('import click\n\n@click.command()\ndef main():\n    pass\n', encoding="utf-8")
    subprocess.run(["git", "add", "pyproject.toml", "cli.py"], cwd=repo, check=True)

    client = TestClient(app)

    health = client.get("/health")
    assert health.status_code == 200
    assert "whack" in health.json()["prefixes"]

    status = client.get("/status", params={"repo_path": str(repo)})
    assert status.status_code == 200
    assert status.json()["is_git_repo"] is True
    assert status.json()["staged_count"] == 2

    classified = client.post(
        "/classify",
        json={"repo_path": str(repo), "override_provider": "rule_based"},
    )
    assert classified.status_code == 200
    msg = classified.json()["message"]
    assert ":" in msg

    committed = client.post("/commit", json={"repo_path": str(repo), "message": msg})
    assert committed.status_code == 200
    assert committed.json()["committed"] is True

    readme_gen = client.post(
        "/generate-readme",
        json={"repo_path": str(repo), "problem_statement": "Developer CLI tool for quick tasks."},
    )
    assert readme_gen.status_code == 200
    assert readme_gen.json()["category"] == "Developer tools"

    applied = client.post(
        "/apply-readme",
        json={"repo_path": str(repo), "markdown": readme_gen.json()["markdown"]},
    )
    assert applied.status_code == 200
    assert (repo / "README.md").is_file()

    history = client.get("/history", params={"repo_path": str(repo)})
    assert history.status_code == 200
    assert len(history.json()["entries"]) >= 3
