"""Configuration loading, saving, and local history storage for WHACKFLOW."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import yaml

from whackflow.models import HistoryEntry, WhackflowConfig

CONFIG_FILENAMES = (".whackflow.yml", ".whackflow.yaml")


def find_config_file(repo_path: str | Path) -> Path | None:
    """Locate .whackflow.yml or .whackflow.yaml inside repo_path."""
    root = Path(repo_path).resolve()
    for name in CONFIG_FILENAMES:
        candidate = root / name
        if candidate.is_file():
            return candidate
    return None


def load_config(repo_path: str | Path) -> WhackflowConfig:
    """Load WhackflowConfig from .whackflow.yml if present, else return defaults."""
    root = Path(repo_path).resolve()
    config_file = find_config_file(root)
    if config_file is None:
        return WhackflowConfig()

    raw_text = config_file.read_text(encoding="utf-8")
    data: dict[str, Any] = yaml.safe_load(raw_text) or {}
    if not isinstance(data, dict):
        return WhackflowConfig()

    config = WhackflowConfig.model_validate(data)
    if not config.problem_statement and config.problem_statement_file:
        ps_path = (root / config.problem_statement_file).resolve()
        if ps_path.is_file() and str(ps_path).startswith(str(root)):
            config.problem_statement = ps_path.read_text(encoding="utf-8").strip()
    return config


def save_config(repo_path: str | Path, config: WhackflowConfig) -> Path:
    """Persist WhackflowConfig to .whackflow.yml in repo_path."""
    root = Path(repo_path).resolve()
    target = find_config_file(root) or (root / ".whackflow.yml")
    payload = config.model_dump(mode="json", exclude_none=True)
    target.write_text(
        yaml.safe_dump(payload, sort_keys=False, default_flow_style=False),
        encoding="utf-8",
    )
    return target


def _history_file(repo_path: str | Path) -> Path:
    """Return the user-home history file path keyed by repository absolute path."""
    root = str(Path(repo_path).resolve())
    digest = hashlib.sha256(root.encode("utf-8")).hexdigest()[:16]
    history_dir = Path.home() / ".whackflow" / "history"
    history_dir.mkdir(parents=True, exist_ok=True)
    return history_dir / f"{digest}.json"


def load_history(repo_path: str | Path, limit: int = 50) -> list[HistoryEntry]:
    """Load recent history entries for a repository."""
    path = _history_file(repo_path)
    if not path.is_file():
        return []
    try:
        items = json.loads(path.read_text(encoding="utf-8"))
        entries = [HistoryEntry.model_validate(item) for item in items]
        return entries[:limit]
    except Exception:
        return []


def append_history(repo_path: str | Path, entry: HistoryEntry, max_entries: int = 100) -> list[HistoryEntry]:
    """Prepend a new HistoryEntry and persist up to max_entries."""
    entries = load_history(repo_path, limit=max_entries)
    entries.insert(0, entry)
    trimmed = entries[:max_entries]
    path = _history_file(repo_path)
    path.write_text(
        json.dumps([item.model_dump(mode="json") for item in trimmed], indent=2),
        encoding="utf-8",
    )
    return trimmed
