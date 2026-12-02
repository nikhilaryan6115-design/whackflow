"""GitHub Action runner for WHACKFLOW README Intelligence."""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Allow running directly without pre-installing the engine package
ENGINE_DIR = Path(__file__).resolve().parent.parent / "engine"
if ENGINE_DIR.is_dir() and str(ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(ENGINE_DIR))

from whackflow.config import load_config  # noqa: E402
from whackflow.models import ProviderType  # noqa: E402
from whackflow.readme_generator.generator import ReadmeGeneratorService  # noqa: E402
from whackflow.repository_analyzer.analyzer import RepositoryAnalyzer  # noqa: E402


def _write_github_output(values: dict[str, str]) -> None:
    out_file = os.environ.get("GITHUB_OUTPUT")
    if not out_file:
        return
    with open(out_file, "a", encoding="utf-8") as fh:
        for k, v in values.items():
            fh.write(f"{k}={v}\n")


def _write_step_summary(markdown: str) -> None:
    summary_file = os.environ.get("GITHUB_STEP_SUMMARY")
    if not summary_file:
        return
    with open(summary_file, "a", encoding="utf-8") as fh:
        fh.write(markdown + "\n")


def main() -> int:
    repo_path = Path(os.environ.get("INPUT_REPO_PATH", ".")).resolve()
    ps_text = os.environ.get("INPUT_PROBLEM_STATEMENT", "").strip() or None
    ps_file = os.environ.get("INPUT_PROBLEM_STATEMENT_FILE", "").strip()
    provider_override = os.environ.get("INPUT_PROVIDER", "").strip()
    model_override = os.environ.get("INPUT_MODEL", "").strip()
    preserve_existing = os.environ.get("INPUT_PRESERVE_EXISTING", "true").lower() != "false"
    dry_run = os.environ.get("INPUT_DRY_RUN", "false").lower() == "true"

    cfg = load_config(repo_path)
    if provider_override:
        cfg.ai.provider = ProviderType(provider_override)
    if model_override:
        cfg.ai.model = model_override

    if not ps_text and ps_file:
        candidate = (repo_path / ps_file).resolve()
        if candidate.is_file() and str(candidate).startswith(str(repo_path)):
            ps_text = candidate.read_text(encoding="utf-8").strip()

    analyzer = RepositoryAnalyzer()
    analysis = analyzer.analyze(repo_path, problem_statement=ps_text, config=cfg)

    generator = ReadmeGeneratorService()
    result = generator.generate(
        repo_path,
        problem_statement=ps_text,
        config=cfg,
        analysis=analysis,
        preserve_existing=preserve_existing,
    )

    if not result.is_valid:
        print(f"::error::README Markdown validation failed: {result.validation_issues}", file=sys.stderr)
        _write_github_output(
            {
                "has_changes": "false",
                "category": result.category.value,
                "is_valid": "false",
                "readme_path": cfg.readme.output_path,
            }
        )
        return 1

    if result.has_changes and not dry_run:
        generator.apply_readme(repo_path, result.markdown, output_path=cfg.readme.output_path)

    _write_github_output(
        {
            "has_changes": "true" if result.has_changes else "false",
            "category": result.category.value,
            "is_valid": "true",
            "readme_path": cfg.readme.output_path,
        }
    )

    summary = [
        "### WHACKFLOW README Intelligence",
        f"- **Category:** {result.category.value}",
        f"- **Provider:** `{result.provider_used}` ({result.source})",
        f"- **Changes detected:** `{result.has_changes}`",
        f"- **Preserved elements:** {', '.join(result.preserved_elements) or 'none'}",
    ]
    if result.fallback_reason:
        summary.append(f"- **Fallback notice:** {result.fallback_reason}")
    _write_step_summary("\n".join(summary))

    print(
        f"WHACKFLOW completed: category={result.category.value}, "
        f"has_changes={result.has_changes}, is_valid={result.is_valid}, source={result.source}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
