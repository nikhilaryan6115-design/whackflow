"""Grounded README generator with existing-content preservation and diffing."""

from __future__ import annotations

import difflib
from pathlib import Path

from whackflow.config import load_config
from whackflow.models import ReadmeGenerationResult, RepositoryAnalysis, WhackflowConfig
from whackflow.providers.base import LLMProviderError
from whackflow.providers.factory import build_provider
from whackflow.readme_generator.preserver import ExistingReadmeMetadata, parse_existing_readme
from whackflow.readme_generator.templates import build_category_adapted_readme
from whackflow.readme_generator.validator import validate_markdown
from whackflow.repository_analyzer.analyzer import RepositoryAnalyzer

README_SYSTEM_PROMPT = """You are WHACKFLOW README Intelligence.
Generate a clean, accurate, developer-grade README.md tailored to the project category.
STRICT RULES:
1. Adapt the structure to the detected project category (AI/ML, Web applications, Fintech, Healthcare, Developer tools, Cybersecurity, APIs, IoT, Mobile applications, or Other).
2. Ground EVERY claim in the provided RepositoryAnalysis JSON and optional problem statement.
3. NEVER invent features, models, datasets, accuracy metrics, benchmarks, endpoints, or CLI flags not present in the facts.
4. Preserve all provided existing badges, images, links, and preserved sections verbatim.
5. Return Markdown only, starting with `# <Project Name>`. Do not wrap the entire output in ```markdown fences."""


class ReadmeGeneratorService:
    """Generates and validates personalized READMEs with strict factual grounding."""

    def __init__(self) -> None:
        self._analyzer = RepositoryAnalyzer()

    def generate(
        self,
        repo_path: str | Path,
        problem_statement: str | None = None,
        config: WhackflowConfig | None = None,
        analysis: RepositoryAnalysis | None = None,
        preserve_existing: bool = True,
    ) -> ReadmeGenerationResult:
        root = Path(repo_path).resolve()
        cfg = config or load_config(root)
        ps_text = problem_statement if problem_statement is not None else cfg.problem_statement

        repo_analysis = analysis or self._analyzer.analyze(
            root, problem_statement=ps_text, config=cfg
        )

        readme_file = root / cfg.readme.output_path
        previous_markdown = (
            readme_file.read_text(encoding="utf-8", errors="replace")
            if readme_file.is_file()
            else ""
        )
        existing_meta = (
            parse_existing_readme(previous_markdown)
            if (preserve_existing and previous_markdown)
            else ExistingReadmeMetadata()
        )

        baseline_md, preserved = build_category_adapted_readme(
            analysis=repo_analysis,
            problem_statement=ps_text,
            existing_meta=existing_meta,
            preserve_badges=cfg.readme.preserve_badges,
            preserve_images=cfg.readme.preserve_images,
            preserve_links=cfg.readme.preserve_links,
            preserve_custom_sections=cfg.readme.preserve_custom_sections,
        )

        final_md = baseline_md
        source = "rule_based"
        provider_used = "rule_based"
        fallback_reason: str | None = None

        provider = build_provider(cfg.ai)
        if provider is not None:
            try:
                user_prompt = self._build_prompt(repo_analysis, ps_text, existing_meta, baseline_md)
                ai_md = provider.complete_text(README_SYSTEM_PROMPT, user_prompt).strip()
                if ai_md.startswith("```markdown"):
                    ai_md = ai_md[len("```markdown") :].strip()
                if ai_md.startswith("```") and ai_md.endswith("```"):
                    ai_md = ai_md[3:-3].strip()
                ai_md = ai_md + "\n"
                ai_md = self._ensure_preserved_elements(ai_md, existing_meta, cfg)
                ai_issues = validate_markdown(ai_md)
                if not ai_issues:
                    final_md = ai_md
                    source = "ai"
                    provider_used = provider.name
                else:
                    fallback_reason = (
                        f"AI output failed validation ({'; '.join(ai_issues)}); used deterministic grounded generator."
                    )
            except LLMProviderError as exc:
                fallback_reason = f"AI provider '{provider.name}' unavailable ({exc}); used deterministic grounded generator."

        issues = validate_markdown(final_md)
        diff_lines = list(
            difflib.unified_diff(
                previous_markdown.splitlines(keepends=True),
                final_md.splitlines(keepends=True),
                fromfile=f"a/{cfg.readme.output_path}",
                tofile=f"b/{cfg.readme.output_path}",
            )
        )
        diff_unified = "".join(diff_lines)
        has_changes = final_md.strip() != previous_markdown.strip()

        return ReadmeGenerationResult(
            markdown=final_md,
            previous_markdown=previous_markdown,
            diff_unified=diff_unified,
            category=repo_analysis.category,
            preserved_elements=preserved,
            validation_issues=issues,
            is_valid=len(issues) == 0,
            has_changes=has_changes,
            source=source,  # type: ignore[arg-type]
            provider_used=provider_used,
            fallback_reason=fallback_reason,
        )

    def apply_readme(self, repo_path: str | Path, markdown: str, output_path: str = "README.md") -> Path:
        """Write developer-approved README content to disk."""
        root = Path(repo_path).resolve()
        target = (root / output_path).resolve()
        if not str(target).startswith(str(root)):
            raise ValueError("Invalid README output path outside repository.")
        target.write_text(markdown.rstrip() + "\n", encoding="utf-8")
        return target

    def _build_prompt(
        self,
        analysis: RepositoryAnalysis,
        problem_statement: str | None,
        existing_meta: ExistingReadmeMetadata,
        baseline_md: str,
    ) -> str:
        facts = analysis.model_dump_json(indent=2)
        preserved_note = (
            f"Badges: {existing_meta.badges}\n"
            f"Images: {existing_meta.images}\n"
            f"Preserved sections: {[s.heading for s in existing_meta.preserved_sections]}"
        )
        return (
            f"Project category: {analysis.category.value}\n"
            f"Problem statement:\n{problem_statement or '(none provided)'}\n\n"
            f"Verified repository facts:\n{facts}\n\n"
            f"Elements to preserve:\n{preserved_note}\n\n"
            f"Reference grounded structure:\n{baseline_md[:4500]}"
        )

    def _ensure_preserved_elements(
        self, markdown: str, existing_meta: ExistingReadmeMetadata, cfg: WhackflowConfig
    ) -> str:
        additions: list[str] = []
        if cfg.readme.preserve_badges and existing_meta.badges:
            missing_badges = [b for b in existing_meta.badges if b not in markdown]
            if missing_badges:
                lines = markdown.splitlines()
                if lines and lines[0].startswith("# "):
                    lines.insert(1, "\n" + " ".join(missing_badges))
                    markdown = "\n".join(lines)
        if cfg.readme.preserve_custom_sections:
            for sec in existing_meta.preserved_sections:
                if sec.heading.lower() not in markdown.lower():
                    additions.append(f"## {sec.heading}\n\n{sec.body}")
            for blk in existing_meta.preserved_blocks:
                if blk not in markdown:
                    additions.append(blk)
        if additions:
            markdown = markdown.rstrip() + "\n\n" + "\n\n".join(additions) + "\n"
        return markdown
