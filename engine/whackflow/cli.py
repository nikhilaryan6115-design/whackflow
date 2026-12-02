"""Command-line interface for WHACKFLOW (Git hooks, CI, and local service)."""

from __future__ import annotations

import json
from pathlib import Path

import click

from whackflow import __version__
from whackflow.classifier.service import CommitClassifierService
from whackflow.config import find_config_file, load_config, save_config
from whackflow.git_integration.git_ops import GitError, get_repo_root, has_staged_changes, is_git_repo
from whackflow.git_integration.hooks import install_hook, is_hook_installed, uninstall_hook
from whackflow.models import ProviderType, WhackflowConfig
from whackflow.readme_generator.generator import ReadmeGeneratorService
from whackflow.repository_analyzer.analyzer import RepositoryAnalyzer
from whackflow.server import run_server


@click.group()
@click.version_option(version=__version__, prog_name="whackflow")
def main() -> None:
    """WHACKFLOW Repository Intelligence CLI."""


@main.command()
@click.option("--path", "repo_path", default=".", help="Repository path.")
@click.option("--provider", type=click.Choice([p.value for p in ProviderType]), default="auto")
@click.option("--model", default="llama3.1", help="Default model name.")
@click.option("--force", is_flag=True, help="Overwrite existing .whackflow.yml.")
def init(repo_path: str, provider: str, model: str, force: bool) -> None:
    """Initialize .whackflow.yml for the repository."""
    root = Path(repo_path).resolve()
    existing = find_config_file(root)
    if existing and not force:
        click.echo(f"WHACKFLOW config already exists at {existing}. Use --force to overwrite.")
        return

    analysis = RepositoryAnalyzer().analyze(root)
    cfg = WhackflowConfig(project_name=analysis.repo_name)
    cfg.ai.provider = ProviderType(provider)
    cfg.ai.model = model
    saved = save_config(root, cfg)
    click.echo(f"Initialized WHACKFLOW config at {saved} (detected category: {analysis.category.value}).")


@main.command()
@click.option("--path", "repo_path", default=".", help="Git repository path.")
def install(repo_path: str) -> None:
    """Install non-destructive WHACKFLOW Git prepare-commit-msg hook."""
    try:
        res = install_hook(repo_path)
        click.echo(f"Installed WHACKFLOW hook at {res['hook_path']}")
        if res.get("preserved_existing_hook"):
            click.echo("Existing Git hook logic was preserved and chained.")
    except GitError as exc:
        raise click.ClickException(str(exc)) from exc


@main.command()
@click.option("--path", "repo_path", default=".", help="Git repository path.")
def uninstall(repo_path: str) -> None:
    """Remove WHACKFLOW Git hook while preserving any user hooks."""
    try:
        res = uninstall_hook(repo_path)
        if res.get("removed"):
            click.echo(f"Removed WHACKFLOW hook from {res['hook_path']}")
        else:
            click.echo("No WHACKFLOW hook was installed.")
    except GitError as exc:
        raise click.ClickException(str(exc)) from exc


@main.command()
@click.option("--path", "repo_path", default=".", help="Repository path.")
@click.option("--repo", "analyze_repo_flag", is_flag=True, help="Analyze repository structure instead of staged diff.")
@click.option("--readme", "generate_readme_flag", is_flag=True, help="Generate README preview without writing.")
@click.option("--problem-statement", default=None, help="Optional problem statement text or path.")
@click.option("--json-output", "as_json", is_flag=True, help="Emit machine-readable JSON.")
def analyze(
    repo_path: str,
    analyze_repo_flag: bool,
    generate_readme_flag: bool,
    problem_statement: str | None,
    as_json: bool,
) -> None:
    """Analyze staged Git changes (default) or repository architecture."""
    root = Path(repo_path).resolve()
    ps_text = problem_statement
    if problem_statement and Path(problem_statement).is_file():
        ps_text = Path(problem_statement).read_text(encoding="utf-8").strip()

    if generate_readme_flag:
        res = ReadmeGeneratorService().generate(root, problem_statement=ps_text)
        if as_json:
            click.echo(res.model_dump_json(indent=2))
            return
        click.echo(f"Category: {res.category.value} | Source: {res.source} | Valid: {res.is_valid}")
        if res.preserved_elements:
            click.echo(f"Preserved: {', '.join(res.preserved_elements)}")
        click.echo("\n--- DIFF ---\n" + (res.diff_unified or "(no diff)"))
        return

    if analyze_repo_flag:
        analysis = RepositoryAnalyzer().analyze(root, problem_statement=ps_text)
        if as_json:
            click.echo(analysis.model_dump_json(indent=2))
            return
        click.echo(f"Repository: {analysis.repo_name}")
        click.echo(f"Category: {analysis.category.value} ({int(analysis.category_confidence * 100)}%)")
        click.echo(f"Frameworks: {', '.join(analysis.frameworks) or 'none'}")
        click.echo(f"Languages: {analysis.languages}")
        click.echo(f"Features: {len(analysis.features)} detected")
        return

    if not is_git_repo(root):
        raise click.ClickException(f"Not a Git repository: {root}")
    if not has_staged_changes(root):
        raise click.ClickException("No staged changes found. Stage files with `git add` first.")

    result = CommitClassifierService().classify_repo(str(root))
    if as_json:
        click.echo(result.model_dump_json(indent=2))
        return
    click.echo(f"Suggested: {result.message}")
    click.echo(f"Confidence: {int(result.confidence * 100)}% ({result.source})")
    if result.ambiguous:
        alts = ", ".join(f"{c.prefix.value} ({int(c.score * 100)}%)" for c in result.candidates)
        click.echo(f"Multi-category signals: {alts}")
    for r in result.reasoning:
        click.echo(f"  - {r}")


@main.command()
@click.option("--path", "repo_path", default=".", help="Repository path.")
@click.option("--provider", type=click.Choice([p.value for p in ProviderType]), default=None)
@click.option("--model", default=None)
@click.option("--base-url", default=None)
@click.option("--json-output", "as_json", is_flag=True)
def config(
    repo_path: str,
    provider: str | None,
    model: str | None,
    base_url: str | None,
    as_json: bool,
) -> None:
    """View or update .whackflow.yml configuration."""
    root = Path(repo_path).resolve()
    cfg = load_config(root)
    changed = False
    if provider is not None:
        cfg.ai.provider = ProviderType(provider)
        changed = True
    if model is not None:
        cfg.ai.model = model
        changed = True
    if base_url is not None:
        cfg.ai.base_url = base_url
        changed = True

    if changed:
        saved = save_config(root, cfg)
        click.echo(f"Updated {saved}")

    if as_json:
        click.echo(cfg.model_dump_json(indent=2))
    else:
        hook_status = is_hook_installed(root)
        click.echo(json.dumps({"config": cfg.model_dump(mode="json"), "hook": hook_status}, indent=2))


@main.command()
@click.option("--host", default="127.0.0.1")
@click.option("--port", default=8765, type=int)
def serve(host: str, port: int) -> None:
    """Run the local WHACKFLOW FastAPI service."""
    click.echo(f"Starting WHACKFLOW Intelligence Engine on http://{host}:{port}")
    run_server(host=host, port=port)


@main.command("readme")
@click.option("--path", "repo_path", default=".", help="Repository path.")
@click.option("--problem-statement", default=None, help="Problem statement text or file path.")
@click.option("--write", is_flag=True, help="Write generated README to disk.")
@click.option("--json-output", "as_json", is_flag=True, help="Emit JSON output.")
def readme_cmd(
    repo_path: str,
    problem_statement: str | None,
    write: bool,
    as_json: bool,
) -> None:
    """Generate and optionally write a personalized README (used by CI/GitHub Actions)."""
    root = Path(repo_path).resolve()
    ps_text = problem_statement
    if problem_statement and Path(problem_statement).is_file():
        ps_text = Path(problem_statement).read_text(encoding="utf-8").strip()

    gen = ReadmeGeneratorService()
    res = gen.generate(root, problem_statement=ps_text)
    if write and res.is_valid and res.has_changes:
        cfg = load_config(root)
        gen.apply_readme(root, res.markdown, output_path=cfg.readme.output_path)

    if as_json:
        click.echo(res.model_dump_json(indent=2))
    else:
        click.echo(f"Category: {res.category.value} | Changes: {res.has_changes} | Valid: {res.is_valid}")


@main.command("hook-prepare")
@click.argument("commit_msg_file")
def hook_prepare(commit_msg_file: str) -> None:
    """Internal entrypoint invoked by prepare-commit-msg Git hook."""
    msg_path = Path(commit_msg_file)
    if not msg_path.is_file():
        return
    repo_root = get_repo_root(Path.cwd())
    if not has_staged_changes(repo_root):
        return

    existing = msg_path.read_text(encoding="utf-8", errors="replace")
    non_comment_lines = [l for l in existing.splitlines() if l.strip() and not l.lstrip().startswith("#")]
    if non_comment_lines:
        # Respect developer's existing commit message
        return

    res = CommitClassifierService().classify_repo(str(repo_root))
    comment_lines = [
        f"# WHACKFLOW suggested commit ({int(res.confidence * 100)}% confidence, {res.source}):",
        "# Edit or accept this message in your editor. Abort by leaving empty.",
    ]
    for reason in res.reasoning[:3]:
        comment_lines.append(f"#   - {reason}")
    if res.candidates:
        alts = ", ".join(f"{c.prefix.value}:{int(c.score * 100)}%" for c in res.candidates[:3])
        comment_lines.append(f"#   Candidates: {alts}")

    msg_path.write_text(
        f"{res.message}\n\n" + "\n".join(comment_lines) + "\n" + existing,
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
