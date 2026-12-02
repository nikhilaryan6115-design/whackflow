"""Category-specific README section blueprints and grounded synthesis."""

from __future__ import annotations

from whackflow.models import ProjectCategory, RepositoryAnalysis
from whackflow.readme_generator.preserver import ExistingReadmeMetadata


def _setup_commands(analysis: RepositoryAnalysis) -> list[str]:
    cmds: list[str] = []
    pm = set(analysis.package_managers)
    configs = set(analysis.config_files)

    if "pip / pyproject" in pm or "pyproject.toml" in configs:
        cmds.append("```bash\npython3 -m venv .venv\nsource .venv/bin/activate\npip install -e .\n```")
    elif "pip" in pm or "requirements.txt" in configs:
        cmds.append("```bash\npython3 -m venv .venv\nsource .venv/bin/activate\npip install -r requirements.txt\n```")

    if "npm" in pm or "package.json" in configs:
        cmds.append("```bash\nnpm install\nnpm run build\n```")

    if "go modules" in pm:
        cmds.append("```bash\ngo mod download\ngo build ./...\n```")
    if "cargo" in pm:
        cmds.append("```bash\ncargo build\n```")

    if not cmds:
        cmds.append("```bash\n# Inspect entry points in the repository root\nls -la\n```")
    return cmds


def _tech_stack_section(analysis: RepositoryAnalysis) -> str:
    lines: list[str] = []
    if analysis.languages:
        langs = ", ".join(f"{k} ({v} files)" for k, v in analysis.languages.items())
        lines.append(f"- **Languages:** {langs}")
    if analysis.frameworks:
        lines.append(f"- **Frameworks & Libraries:** {', '.join(analysis.frameworks)}")
    if analysis.package_managers:
        lines.append(f"- **Tooling:** {', '.join(analysis.package_managers)}")
    if analysis.dependencies:
        deps = ", ".join(f"`{d}`" for d in analysis.dependencies[:18])
        lines.append(f"- **Key Dependencies:** {deps}")
    return "\n".join(lines) if lines else "- Stack inspected directly from repository files."


def _architecture_section(analysis: RepositoryAnalysis) -> str:
    lines: list[str] = []
    if analysis.architecture_layers:
        lines.append("### Observed Layers")
        for layer in analysis.architecture_layers:
            lines.append(f"- {layer}")
    if analysis.entry_points:
        lines.append("\n### Entry Points")
        for ep in analysis.entry_points:
            lines.append(f"- `{ep}`")
    if analysis.directory_summary:
        lines.append("\n### Directory Layout")
        for d in analysis.directory_summary:
            lines.append(f"- {d}")
    return "\n".join(lines)


def _testing_section(analysis: RepositoryAnalysis) -> str:
    lines: list[str] = []
    if analysis.test_files:
        lines.append("Observed test modules:")
        for tf in analysis.test_files[:10]:
            lines.append(f"- `{tf}`")
        if "Pytest" in analysis.frameworks or any(tf.endswith(".py") for tf in analysis.test_files):
            lines.append("\n```bash\npytest\n```")
        if "Jest / Vitest" in analysis.frameworks or any(tf.endswith((".ts", ".js")) for tf in analysis.test_files):
            lines.append("\n```bash\nnpm test\n```")
    else:
        lines.append("No dedicated test files detected in the repository yet.")
    return "\n".join(lines)


def _features_block(analysis: RepositoryAnalysis) -> str:
    items: list[str] = []
    for f in analysis.features[:10]:
        items.append(f"- {f}")
    for ep in analysis.endpoints[:8]:
        items.append(f"- Endpoint `{ep}`")
    for cmd in analysis.cli_commands[:8]:
        items.append(f"- Command {cmd}")
    if not items:
        return "- Core functionality is organized across the observed modules listed below."
    return "\n".join(items)


def build_category_adapted_readme(
    analysis: RepositoryAnalysis,
    problem_statement: str | None,
    existing_meta: ExistingReadmeMetadata,
    preserve_badges: bool = True,
    preserve_images: bool = True,
    preserve_links: bool = True,
    preserve_custom_sections: bool = True,
) -> tuple[str, list[str]]:
    """Build a tailored, strictly grounded README adapted to the detected project category."""
    preserved: list[str] = []
    parts: list[str] = []

    title = existing_meta.title or analysis.repo_name
    parts.append(f"# {title}")

    if preserve_badges and existing_meta.badges:
        parts.append(" ".join(existing_meta.badges))
        preserved.append(f"{len(existing_meta.badges)} badge(s)")

    # Category-aware tagline
    fw_summary = ", ".join(analysis.frameworks[:4]) if analysis.frameworks else ", ".join(list(analysis.languages.keys())[:3]) or "software components"
    parts.append(f"> **{analysis.category.value}** repository built with {fw_summary}.")

    if preserve_images and existing_meta.images:
        parts.append("\n".join(existing_meta.images[:3]))
        preserved.append(f"{len(existing_meta.images[:3])} image(s)")

    # Overview / Problem Statement
    parts.append("## Overview")
    if problem_statement and problem_statement.strip():
        parts.append(problem_statement.strip())
    else:
        parts.append(
            f"`{analysis.repo_name}` is categorized as **{analysis.category.value}** "
            f"(signals: {', '.join(analysis.category_signals[:4]) or 'repository structure'})."
        )

    cat = analysis.category

    # Category-specific sections
    if cat == ProjectCategory.AI_ML:
        parts.append("## Model & Pipeline Capabilities\n" + _features_block(analysis))
        parts.append("## Pipeline Architecture\n" + _architecture_section(analysis))
        parts.append("## Dependencies & ML Stack\n" + _tech_stack_section(analysis))
        parts.append("## Local Setup & Inference\n" + "\n\n".join(_setup_commands(analysis)))
        parts.append("## Evaluation & Verification\n" + _testing_section(analysis))

    elif cat == ProjectCategory.WEB_APP:
        parts.append("## Application Features\n" + _features_block(analysis))
        parts.append("## UI & Application Architecture\n" + _architecture_section(analysis))
        parts.append("## Frontend & Backend Stack\n" + _tech_stack_section(analysis))
        parts.append("## Getting Started\n" + "\n\n".join(_setup_commands(analysis)))
        parts.append("## Verification & Tests\n" + _testing_section(analysis))

    elif cat == ProjectCategory.DEV_TOOLS:
        parts.append("## Developer Capabilities & Commands\n" + _features_block(analysis))
        parts.append("## Extension / Tooling Architecture\n" + _architecture_section(analysis))
        parts.append("## Stack & Dependencies\n" + _tech_stack_section(analysis))
        parts.append("## Installation & Local Development\n" + "\n\n".join(_setup_commands(analysis)))
        parts.append("## Test Suite\n" + _testing_section(analysis))

    elif cat == ProjectCategory.FINTECH:
        parts.append("## Financial Workflows & Capabilities\n" + _features_block(analysis))
        parts.append("## System & Controls Architecture\n" + _architecture_section(analysis))
        parts.append("## Technology Stack\n" + _tech_stack_section(analysis))
        parts.append("## Environment Setup\n" + "\n\n".join(_setup_commands(analysis)))
        parts.append("## Audit & Automated Tests\n" + _testing_section(analysis))

    elif cat == ProjectCategory.HEALTHCARE:
        parts.append("## Clinical & Health Workflows\n" + _features_block(analysis))
        parts.append("## System Architecture & Data Flow\n" + _architecture_section(analysis))
        parts.append("## Technology Stack\n" + _tech_stack_section(analysis))
        parts.append("## Local Setup\n" + "\n\n".join(_setup_commands(analysis)))
        parts.append("## Validation & Tests\n" + _testing_section(analysis))

    elif cat == ProjectCategory.CYBERSECURITY:
        parts.append("## Security Capabilities\n" + _features_block(analysis))
        parts.append("## Detection & Defense Architecture\n" + _architecture_section(analysis))
        parts.append("## Technology Stack\n" + _tech_stack_section(analysis))
        parts.append("## Deployment & Usage\n" + "\n\n".join(_setup_commands(analysis)))
        parts.append("## Verification\n" + _testing_section(analysis))

    elif cat == ProjectCategory.APIS:
        ep_block = "\n".join(f"- `{ep}`" for ep in analysis.endpoints) if analysis.endpoints else _features_block(analysis)
        parts.append("## API Endpoints & Services\n" + ep_block)
        parts.append("## Service Architecture\n" + _architecture_section(analysis))
        parts.append("## Tech Stack\n" + _tech_stack_section(analysis))
        parts.append("## Running the Service\n" + "\n\n".join(_setup_commands(analysis)))
        parts.append("## API Tests\n" + _testing_section(analysis))

    elif cat == ProjectCategory.IOT:
        parts.append("## Device & Telemetry Capabilities\n" + _features_block(analysis))
        parts.append("## Edge-to-Service Architecture\n" + _architecture_section(analysis))
        parts.append("## Hardware & Software Stack\n" + _tech_stack_section(analysis))
        parts.append("## Setup & Deployment\n" + "\n\n".join(_setup_commands(analysis)))
        parts.append("## Hardware / Integration Tests\n" + _testing_section(analysis))

    elif cat == ProjectCategory.MOBILE_APP:
        parts.append("## App Screens & Capabilities\n" + _features_block(analysis))
        parts.append("## Mobile Architecture\n" + _architecture_section(analysis))
        parts.append("## Mobile Stack\n" + _tech_stack_section(analysis))
        parts.append("## Build & Run\n" + "\n\n".join(_setup_commands(analysis)))
        parts.append("## Testing\n" + _testing_section(analysis))

    else:
        parts.append("## Key Features\n" + _features_block(analysis))
        parts.append("## Architecture\n" + _architecture_section(analysis))
        parts.append("## Tech Stack\n" + _tech_stack_section(analysis))
        parts.append("## Getting Started\n" + "\n\n".join(_setup_commands(analysis)))
        parts.append("## Testing\n" + _testing_section(analysis))

    # Preserve important custom sections from the original README
    if preserve_custom_sections and existing_meta.preserved_sections:
        for sec in existing_meta.preserved_sections:
            heading_prefix = "#" * max(2, sec.level)
            parts.append(f"{heading_prefix} {sec.heading}\n\n{sec.body}")
            preserved.append(f"section `{sec.heading}`")

    if preserve_custom_sections and existing_meta.preserved_blocks:
        for blk in existing_meta.preserved_blocks:
            parts.append(blk)
        preserved.append(f"{len(existing_meta.preserved_blocks)} whackflow:preserve block(s)")

    if preserve_links and existing_meta.links:
        unseen_links = [lnk for lnk in existing_meta.links if lnk not in "\n\n".join(parts)]
        if unseen_links:
            links_md = "\n".join(f"- {lnk}" for lnk in unseen_links[:12])
            parts.append(f"## References & Links\n\n{links_md}")
            preserved.append(f"{len(unseen_links[:12])} existing link(s)")

    markdown = "\n\n".join(p.strip() for p in parts if p.strip()) + "\n"
    return markdown, preserved
