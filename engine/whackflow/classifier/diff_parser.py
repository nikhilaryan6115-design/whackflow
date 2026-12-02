"""Unified Git diff parser for commit classification."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from whackflow.models import ChangedFile

EXT_TO_LANGUAGE: dict[str, str] = {
    ".py": "Python",
    ".ts": "TypeScript",
    ".tsx": "TypeScript React",
    ".js": "JavaScript",
    ".jsx": "JavaScript React",
    ".css": "CSS",
    ".scss": "SCSS",
    ".html": "HTML",
    ".md": "Markdown",
    ".mdx": "MDX",
    ".json": "JSON",
    ".yml": "YAML",
    ".yaml": "YAML",
    ".toml": "TOML",
    ".sql": "SQL",
    ".sh": "Shell",
    ".go": "Go",
    ".rs": "Rust",
    ".java": "Java",
    ".kt": "Kotlin",
    ".swift": "Swift",
    ".c": "C",
    ".cpp": "C++",
    ".ipynb": "Jupyter Notebook",
}

SYMBOL_PATTERNS = [
    re.compile(r"^\+\s*(?:async\s+)?def\s+([a-zA-Z_][a-zA-Z0-9_]*)"),
    re.compile(r"^\+\s*class\s+([a-zA-Z_][a-zA-Z0-9_]*)"),
    re.compile(r"^\+\s*(?:export\s+)?(?:async\s+)?function\s+([a-zA-Z_][a-zA-Z0-9_]*)"),
    re.compile(r"^\+\s*(?:export\s+)?(?:const|let)\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*=\s*(?:async\s*)?\("),
    re.compile(r"^\+\s*(?:export\s+)?(?:interface|type|class)\s+([a-zA-Z_][a-zA-Z0-9_]*)"),
    re.compile(r"^\+\s*@(?:app|router)\.(?:get|post|put|delete|patch)\([\"']([^\"']+)[\"']"),
]


@dataclass
class ParsedDiff:
    """Structured representation of a Git unified diff."""

    raw_diff: str
    files: list[ChangedFile] = field(default_factory=list)
    added_lines: list[str] = field(default_factory=list)
    removed_lines: list[str] = field(default_factory=list)
    hunk_headers: list[str] = field(default_factory=list)
    symbols_added: list[str] = field(default_factory=list)
    total_additions: int = 0
    total_deletions: int = 0


def detect_language(path: str) -> str:
    """Infer programming/markup language from a file path."""
    suffix = Path(path).suffix.lower()
    if suffix in EXT_TO_LANGUAGE:
        return EXT_TO_LANGUAGE[suffix]
    name = Path(path).name.lower()
    if name in {"dockerfile", "makefile"}:
        return name.capitalize()
    return "text"


def parse_unified_diff(
    diff_text: str,
    status_map: dict[str, str] | None = None,
    numstat: list[tuple[int, int, str]] | None = None,
) -> ParsedDiff:
    """Parse unified diff output into structured file and line change data."""
    parsed = ParsedDiff(raw_diff=diff_text)
    status_lookup = status_map or {}
    numstat_lookup = {path: (adds, dels) for adds, dels, path in (numstat or [])}

    current_path: str | None = None
    file_adds = 0
    file_dels = 0
    file_status = "M"
    file_snippets: list[str] = []
    seen_paths: set[str] = set()

    def _flush_current() -> None:
        nonlocal current_path, file_adds, file_dels, file_status, file_snippets
        if not current_path:
            return
        seen_paths.add(current_path)
        adds, dels = numstat_lookup.get(current_path, (file_adds, file_dels))
        st = status_lookup.get(current_path, file_status)
        if st not in {"A", "M", "D", "R", "C", "T", "U"}:
            st = "M"
        summary = "; ".join(file_snippets[:3])
        parsed.files.append(
            ChangedFile(
                path=current_path,
                status=st,  # type: ignore[arg-type]
                additions=adds,
                deletions=dels,
                language=detect_language(current_path),
                summary=summary,
            )
        )
        parsed.total_additions += adds
        parsed.total_deletions += dels

    for line in diff_text.splitlines():
        if line.startswith("diff --git "):
            _flush_current()
            file_adds = 0
            file_dels = 0
            file_status = "M"
            file_snippets = []
            parts = line.split(" b/", 1)
            current_path = parts[1].strip() if len(parts) == 2 else line.split()[-1].lstrip("b/")
            continue

        if current_path is None:
            continue

        if line.startswith("new file mode"):
            file_status = "A"
        elif line.startswith("deleted file mode"):
            file_status = "D"
        elif line.startswith("rename from "):
            file_status = "R"
        elif line.startswith("@@ "):
            parsed.hunk_headers.append(line)
            if "@@" in line[3:]:
                ctx = line.split("@@", 2)[-1].strip()
                if ctx and ctx not in file_snippets:
                    file_snippets.append(ctx[:80])
        elif line.startswith("+") and not line.startswith("+++"):
            content = line[1:]
            file_adds += 1
            parsed.added_lines.append(content)
            for pattern in SYMBOL_PATTERNS:
                m = pattern.match(line)
                if m:
                    sym = m.group(1)
                    if sym not in parsed.symbols_added:
                        parsed.symbols_added.append(sym)
                    if f"added {sym}" not in file_snippets:
                        file_snippets.append(f"added {sym}")
                    break
        elif line.startswith("-") and not line.startswith("---"):
            file_dels += 1
            parsed.removed_lines.append(line[1:])

    _flush_current()

    # Handle files present in numstat/status_map (e.g., binary files without diff hunks)
    for path, (adds, dels) in numstat_lookup.items():
        if path not in seen_paths:
            st = status_lookup.get(path, "M")
            parsed.files.append(
                ChangedFile(
                    path=path,
                    status=st if st in {"A", "M", "D", "R", "C", "T", "U"} else "M",  # type: ignore[arg-type]
                    additions=adds,
                    deletions=dels,
                    language=detect_language(path),
                    summary="binary or metadata change",
                )
            )
            parsed.total_additions += adds
            parsed.total_deletions += dels

    return parsed
