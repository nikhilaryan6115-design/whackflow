"""Markdown validation for generated README files."""

from __future__ import annotations

import re

PLACEHOLDER_PATTERNS = (
    re.compile(r"\[insert [^\]]+\]", re.IGNORECASE),
    re.compile(r"\bTODO:\b"),
    re.compile(r"\bTBD\b"),
    re.compile(r"<your-[a-z0-9\-]+>", re.IGNORECASE),
)


def validate_markdown(markdown: str) -> list[str]:
    """Return a list of structural or grounding validation warnings/errors."""
    issues: list[str] = []
    if not markdown.strip():
        return ["Generated README is empty."]

    lines = markdown.splitlines()
    if not any(line.startswith("# ") for line in lines):
        issues.append("Missing top-level H1 heading (`# Project Name`).")

    # Check balanced fenced code blocks
    fence_count = sum(1 for line in lines if line.strip().startswith("```"))
    if fence_count % 2 != 0:
        issues.append("Unbalanced Markdown code fence (```).")

    # Check empty headings
    for idx, line in enumerate(lines, start=1):
        if re.match(r"^#{1,6}\s*$", line):
            issues.append(f"Empty heading at line {idx}.")

    # Check banned placeholder strings
    for pat in PLACEHOLDER_PATTERNS:
        m = pat.search(markdown)
        if m:
            issues.append(f"Contains ungrounded placeholder text: `{m.group(0)}`.")

    return issues
