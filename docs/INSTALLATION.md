# WHACKFLOW Installation & Setup Guide

## 1. Install the Python Intelligence Engine

```bash
cd engine
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Verify the CLI and run tests:

```bash
whackflow --help
pytest -v
```

Start the local FastAPI engine for Chrome Extension communication:

```bash
whackflow serve --host 127.0.0.1 --port 8765
```

## 2. Build & Load the Google Chrome Extension (Manifest V3)

1. Build the TypeScript bundle and assets:

```bash
cd extension
npm install
npm run build
npm test
```

2. Load into Google Chrome:
   - Open `chrome://extensions`
   - Enable **Developer mode** (top right)
   - Click **Load unpacked**
   - Select `whackflow/extension/dist`
   - Pin **WHACKFLOW** from the Chrome Extensions toolbar and click the icon to open the **Side Panel** (or click **Open WHACKFLOW Side Panel** in the popup).
   - Enter the local path of any Git repository (for example, one of the repositories in `examples/`), then click **Load**.

A distributable zip archive is also generated at `extension/whackflow-chrome-extension.zip`.

## 3. Optional Git Hook Integration

Inside any local Git repository:

```bash
whackflow init --path .
whackflow install --path .
```

To remove only WHACKFLOW's hook while preserving your existing hooks:

```bash
whackflow uninstall --path .
```

## 4. GitHub Action Integration

Copy `.github/workflows/whackflow-readme.yml` and `.whackflow.yml.example` (as `.whackflow.yml`) into your repository. The workflow triggers on relevant code pushes and supports `workflow_dispatch` manual runs, opening a PR by default with loop prevention (`[skip whackflow]`).
