"""Pydantic domain models for WHACKFLOW."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


class CommitPrefix(str, Enum):
    """Supported WHACKFLOW semantic commit prefixes."""

    WHACK = "whack"
    UNBREAK = "unbreak"
    POLISH = "polish"
    BRAINWAVE = "brainwave"
    EXPERIMENT = "experiment"
    BLUEPRINT = "blueprint"
    SCRIBBLE = "scribble"
    TUNE = "tune"
    CHECKPOINT = "checkpoint"


PREFIX_DEFINITIONS: dict[CommitPrefix, dict[str, str]] = {
    CommitPrefix.WHACK: {
        "label": "New features",
        "description": "New user-facing features, endpoints, commands, or core capabilities.",
    },
    CommitPrefix.UNBREAK: {
        "label": "Bug fixes",
        "description": "Fixes for defects, crashes, regressions, edge-case errors, or broken behavior.",
    },
    CommitPrefix.POLISH: {
        "label": "UI/UX improvements",
        "description": "Visual refinements, styling, layout, accessibility, copy, and user experience.",
    },
    CommitPrefix.BRAINWAVE: {
        "label": "AI/ML implementations",
        "description": "Models, embeddings, prompts, training loops, inference pipelines, or LLM integrations.",
    },
    CommitPrefix.EXPERIMENT: {
        "label": "Experiments and prototypes",
        "description": "Exploratory prototypes, spikes, proof-of-concepts, benchmarks, or ablation scripts.",
    },
    CommitPrefix.BLUEPRINT: {
        "label": "Architecture and refactoring",
        "description": "Structural refactors, module boundaries, interfaces, schemas, or build/project layout.",
    },
    CommitPrefix.SCRIBBLE: {
        "label": "Documentation",
        "description": "README updates, guides, docstrings, comments, and developer documentation.",
    },
    CommitPrefix.TUNE: {
        "label": "Performance improvements",
        "description": "Caching, batching, concurrency, query/algorithmic optimization, or memory reduction.",
    },
    CommitPrefix.CHECKPOINT: {
        "label": "Testing and validation",
        "description": "Unit/integration tests, fixtures, CI checks, linters, or validation scripts.",
    },
}


class ProjectCategory(str, Enum):
    """Supported repository categories for README personalization."""

    AI_ML = "AI/ML"
    WEB_APP = "Web applications"
    FINTECH = "Fintech"
    HEALTHCARE = "Healthcare"
    DEV_TOOLS = "Developer tools"
    CYBERSECURITY = "Cybersecurity"
    APIS = "APIs"
    IOT = "IoT"
    MOBILE_APP = "Mobile applications"
    OTHER = "Other"


class ProviderType(str, Enum):
    """Supported AI provider backends."""

    AUTO = "auto"
    OLLAMA = "ollama"
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    GEMINI = "gemini"
    RULE_BASED = "rule_based"


class ProviderConfig(BaseModel):
    """Configuration for the provider-independent AI interface."""

    provider: ProviderType = Field(default=ProviderType.AUTO)
    model: str = Field(default="llama3.1")
    base_url: str | None = Field(default=None)
    api_key_env: str | None = Field(default=None)
    timeout_seconds: float = Field(default=20.0, ge=1.0, le=120.0)
    temperature: float = Field(default=0.15, ge=0.0, le=1.0)


class CommitConfig(BaseModel):
    """Configuration for commit classification behavior."""

    auto_analyze_on_stage: bool = True
    require_approval: bool = True
    ambiguity_threshold: float = Field(default=0.16, ge=0.0, le=1.0)
    max_description_length: int = Field(default=72, ge=24, le=120)


class ReadmeConfig(BaseModel):
    """Configuration for README intelligence and preservation."""

    output_path: str = "README.md"
    preserve_badges: bool = True
    preserve_links: bool = True
    preserve_images: bool = True
    preserve_custom_sections: bool = True
    include_architecture: bool = True
    target_branch_prefix: str = "docs/whackflow-readme"


class WhackflowConfig(BaseModel):
    """Root configuration model loaded from .whackflow.yml."""

    project_name: str | None = None
    problem_statement: str | None = None
    problem_statement_file: str | None = None
    ai: ProviderConfig = Field(default_factory=ProviderConfig)
    commit: CommitConfig = Field(default_factory=CommitConfig)
    readme: ReadmeConfig = Field(default_factory=ReadmeConfig)
    ignore_paths: list[str] = Field(
        default_factory=lambda: [
            ".git",
            "node_modules",
            ".venv",
            "venv",
            "__pycache__",
            "dist",
            "build",
            ".next",
            "out",
            ".pytest_cache",
        ]
    )


class ChangedFile(BaseModel):
    """A single file changed in a Git diff."""

    path: str
    status: Literal["A", "M", "D", "R", "C", "T", "U"] = "M"
    additions: int = 0
    deletions: int = 0
    language: str = "unknown"
    summary: str = ""


class CategoryCandidate(BaseModel):
    """Ranked classification candidate for multi-category detection."""

    prefix: CommitPrefix
    score: float = Field(ge=0.0, le=1.0)
    reasons: list[str] = Field(default_factory=list)


class CommitClassification(BaseModel):
    """Structured output of staged diff analysis and commit classification."""

    prefix: CommitPrefix
    description: str
    message: str
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: list[str] = Field(default_factory=list)
    candidates: list[CategoryCandidate] = Field(default_factory=list)
    ambiguous: bool = False
    files_analyzed: list[ChangedFile] = Field(default_factory=list)
    total_additions: int = 0
    total_deletions: int = 0
    source: Literal["ai", "rule_based"] = "rule_based"
    provider_used: str = "rule_based"
    fallback_reason: str | None = None


class RepositoryAnalysis(BaseModel):
    """Structured inspection of a repository's stack, features, and structure."""

    repo_name: str
    root_path: str
    category: ProjectCategory
    category_confidence: float = Field(ge=0.0, le=1.0)
    category_signals: list[str] = Field(default_factory=list)
    languages: dict[str, int] = Field(default_factory=dict)
    frameworks: list[str] = Field(default_factory=list)
    dependencies: list[str] = Field(default_factory=list)
    package_managers: list[str] = Field(default_factory=list)
    entry_points: list[str] = Field(default_factory=list)
    features: list[str] = Field(default_factory=list)
    endpoints: list[str] = Field(default_factory=list)
    cli_commands: list[str] = Field(default_factory=list)
    architecture_layers: list[str] = Field(default_factory=list)
    directory_summary: list[str] = Field(default_factory=list)
    test_files: list[str] = Field(default_factory=list)
    config_files: list[str] = Field(default_factory=list)
    existing_readme_present: bool = False
    existing_readme_path: str | None = None
    existing_badges: list[str] = Field(default_factory=list)
    existing_links: list[str] = Field(default_factory=list)
    existing_images: list[str] = Field(default_factory=list)
    existing_sections: list[str] = Field(default_factory=list)
    git_branch: str | None = None
    recent_commits: list[str] = Field(default_factory=list)


class ReadmeGenerationResult(BaseModel):
    """Generated README with validation, preservation report, and diff."""

    markdown: str
    previous_markdown: str = ""
    diff_unified: str = ""
    category: ProjectCategory
    preserved_elements: list[str] = Field(default_factory=list)
    validation_issues: list[str] = Field(default_factory=list)
    is_valid: bool = True
    has_changes: bool = True
    source: Literal["ai", "rule_based"] = "rule_based"
    provider_used: str = "rule_based"
    fallback_reason: str | None = None


class HistoryEntry(BaseModel):
    """Recorded WHACKFLOW action for the History sidebar."""

    id: str
    timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    kind: Literal["commit_analysis", "commit_executed", "readme_generated", "readme_applied"]
    summary: str
    detail: dict[str, Any] = Field(default_factory=dict)
