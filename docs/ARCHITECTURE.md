# WHACKFLOW Architecture

WHACKFLOW consists of three decoupled components sharing a single Python Intelligence Engine:

1. **Google Chrome Extension (Manifest V3) (`extension/`)**
   - **Side Panel (`sidepanel.html`, `src/views/sidepanel.ts`)**: Primary interface containing Overview, Commit Intelligence, README Intelligence, Repository Configuration, and History views.
   - **Popup (`popup.html`, `src/views/popup.ts`)**: Quick status summary and Side Panel launcher.
   - **Background Service Worker (`src/background/service_worker.ts`)**: Configures `chrome.sidePanel` behavior and tracks active GitHub tab context.
   - **GitHub Content Script (`src/content/github_detector.ts`)**: Detects active `github.com/<owner>/<repo>` / PR / branch context.

2. **Python Intelligence Engine (`engine/whackflow/`)**
   - **`providers/`**: Provider-independent `LLMProvider` interface supporting Ollama, OpenAI-compatible endpoints, Anthropic, Gemini, and deterministic rule-based fallback.
   - **`classifier/`**: Unified diff parser, weighted multi-signal classifier across all 9 semantic prefixes (`whack`, `unbreak`, `polish`, `brainwave`, `experiment`, `blueprint`, `scribble`, `tune`, `checkpoint`), ambiguity/multi-category scoring, and AI refinement with automatic fallback.
   - **`repository_analyzer/`**: Multi-language AST, dependency, framework, endpoint, CLI command, and architecture inspection across 10 project categories.
   - **`readme_generator/`**: Category-adapted README synthesis, preservation of existing badges/images/links/custom sections, Markdown validation, and unified diff generation.
   - **`git_integration/`**: Real `git` CLI operations (`diff --cached`, `commit`) and non-destructive `prepare-commit-msg` hook management.
   - **`server.py` & `cli.py`**: FastAPI localhost service (`127.0.0.1:8765`) with CORS for Chrome MV3 and standalone CLI (`whackflow init|install|uninstall|analyze|config|serve|readme`).

3. **GitHub Action (`github-action/` & `.github/workflows/whackflow-readme.yml`)**
   - Executes the same `whackflow` Python engine in CI, validates Markdown, detects real diffs, and opens a pull request by default with infinite-loop safeguards.
