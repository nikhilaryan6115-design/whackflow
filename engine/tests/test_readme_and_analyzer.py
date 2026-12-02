"""Tests for repository analysis, category adaptation, and README preservation."""

from __future__ import annotations

from pathlib import Path

from whackflow.models import ProjectCategory, ProviderConfig, ProviderType, WhackflowConfig
from whackflow.readme_generator.generator import ReadmeGeneratorService
from whackflow.repository_analyzer.analyzer import RepositoryAnalyzer


def test_ai_ml_repo_analysis_and_category_readme(tmp_path: Path) -> None:
    (tmp_path / "requirements.txt").write_text("torch>=2.2\ntransformers>=4.40\npytest\n", encoding="utf-8")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "train.py").write_text(
        '"""Training loop for document embeddings."""\nimport torch\n\ndef train_epoch():\n    pass\n',
        encoding="utf-8",
    )
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_train.py").write_text("def test_epoch(): assert True\n", encoding="utf-8")

    analyzer = RepositoryAnalyzer()
    analysis = analyzer.analyze(tmp_path, problem_statement="Build a local RAG document classifier.")
    assert analysis.category == ProjectCategory.AI_ML
    assert "PyTorch" in analysis.frameworks
    assert "Transformers" in analysis.frameworks

    gen = ReadmeGeneratorService()
    res = gen.generate(
        tmp_path,
        problem_statement="Build a local RAG document classifier.",
        config=WhackflowConfig(ai=ProviderConfig(provider=ProviderType.RULE_BASED)),
    )
    assert res.is_valid
    assert "## Model & Pipeline Capabilities" in res.markdown
    assert "## Evaluation & Verification" in res.markdown
    assert "local RAG document classifier" in res.markdown


def test_web_app_readme_preservation(tmp_path: Path) -> None:
    (tmp_path / "package.json").write_text(
        '{"name": "pulse-ui", "dependencies": {"react": "^18.0.0", "tailwindcss": "^3.4.0"}}',
        encoding="utf-8",
    )
    (tmp_path / "src" / "components").mkdir(parents=True)
    (tmp_path / "src" / "components" / "Chart.tsx").write_text(
        "export function ChartWidget() { return null; }\n",
        encoding="utf-8",
    )
    existing = """# Pulse UI

![CI](https://img.shields.io/badge/ci-passing-brightgreen)

![Preview](docs/preview.png)

## Overview
Old generic text.

## License
MIT License - Copyright 2026 Pulse Team.

<!-- whackflow:preserve -->
Custom team note: built at wHACKiest Hackathon.
<!-- /whackflow:preserve -->
"""
    (tmp_path / "README.md").write_text(existing, encoding="utf-8")

    gen = ReadmeGeneratorService()
    res = gen.generate(
        tmp_path,
        config=WhackflowConfig(ai=ProviderConfig(provider=ProviderType.RULE_BASED)),
    )
    assert res.category == ProjectCategory.WEB_APP
    assert res.is_valid
    assert res.has_changes
    assert "img.shields.io/badge/ci-passing-brightgreen" in res.markdown
    assert "![Preview](docs/preview.png)" in res.markdown
    assert "MIT License - Copyright 2026 Pulse Team." in res.markdown
    assert "Custom team note: built at wHACKiest Hackathon." in res.markdown
    assert "## UI & Application Architecture" in res.markdown
    assert "--- a/README.md" in res.diff_unified
