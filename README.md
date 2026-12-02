# WHACKFLOW — Repository Intelligence

**WHACKFLOW** is an extension-first developer tool combining a **Google Chrome Extension (Manifest V3)** Side Panel UI, an independent **Python Intelligence Engine** (FastAPI + Pydantic + multi-provider AI with deterministic rule-based fallback), **Git Hook CLI integration**, and a **reusable GitHub Action** for grounded README generation.

## Components

1. **Google Chrome Extension (Manifest V3)** (`extension/`)
   - Side Panel with 5 views: **Overview**, **Commit Intelligence**, **README Intelligence**, **Repository Configuration**, and **History**.
   - GitHub repository/PR context detection via Manifest V3 content script.
   - Real staged Git diff analysis, confidence scoring, multi-category candidates, manual prefix selection, editable commit message, and explicit developer-approved `git commit` execution via the local engine.
   - Workspace inspection, hackathon problem statement input/upload, Markdown preview, old-vs-new unified diff comparison, and approval-gated `README.md` updates.
2. **Python Intelligence Engine** (`engine/`)
   - Provider-independent AI interface (`auto`, `ollama`, `openai`, `anthropic`, `gemini`, `rule_based`) with automatic fallback on provider error.
   - Supports all 9 semantic prefixes: `whack`, `unbreak`, `polish`, `brainwave`, `experiment`, `blueprint`, `scribble`, `tune`, `checkpoint`.
   - Adapts README structure to 10 project categories while preserving existing badges, images, links, and custom sections without inventing unverified claims.
3. **Git Hook CLI & GitHub Action** (`engine/whackflow/cli.py`, `github-action/`, `.github/workflows/whackflow-readme.yml`)
   - Non-destructive `whackflow init`, `install`, `uninstall`, `analyze`, `config`, `serve`, and `readme` commands.
   - Automated PR-based README updates in GitHub Actions with loop protection (`[skip whackflow]`).

## Quick Start

See [docs/INSTALLATION.md](docs/INSTALLATION.md) for full setup, Chrome "Load unpacked" instructions, and packaging details, and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for component design.
