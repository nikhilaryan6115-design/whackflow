"""Parser for extracting and preserving valuable existing README elements."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

PRESERVED_SECTION_KEYWORDS = (
    "license",
    "acknowledg",
    "contributor",
    "credit",
    "sponsor",
    "author",
    "team",
    "citation",
    "demo",
    "screenshot",
    "changelog",
    "security",
    "roadmap",
)

BADGE_PATTERN = re.compile(
    r"(?:\[!\[[^\]]*\]\([^\)]+\)\]\([^\)]+\)|!\[[^\]]*(?:badge|shield|status|ci|license|version|build)[^\]]*\]\([^\)]+\)|!\[[^\]]*\]\(https?://(?:img\.shields\.io|badge\.fury\.io)[^\)]+\))",
    re.IGNORECASE,
)
IMAGE_PATTERN = re.compile(r"!\[([^\]]*)\]\(([^\)]+)\)")
LINK_PATTERN = re.compile(r"(?<!!)\[([^\]]+)\]\((https?://[^\)]+)\)")
PRESERVE_BLOCK_PATTERN = re.compile(
    r"<!--\s*whackflow:preserve\s*-->(.*?)<!--\s*/whackflow:preserve\s*-->",
    re.DOTALL | re.IGNORECASE,
)


@dataclass
class ReadmeSection:
    level: int
    heading: str
    body: str


@dataclass
class ExistingReadmeMetadata:
    raw_text: str = ""
    title: str = ""
    badges: list[str] = field(default_factory=list)
    images: list[str] = field(default_factory=list)
    links: list[str] = field(default_factory=list)
    sections: list[ReadmeSection] = field(default_factory=list)
    preserved_sections: list[ReadmeSection] = field(default_factory=list)
    preserved_blocks: list[str] = field(default_factory=list)


def parse_existing_readme(content: str) -> ExistingReadmeMetadata:
    """Extract badges, images, links, and custom sections from an existing README."""
    meta = ExistingReadmeMetadata(raw_text=content)
    if not content.strip():
        return meta

    # Extract explicit preserve blocks
    for match in PRESERVE_BLOCK_PATTERN.finditer(content):
        block = match.group(0).strip()
        if block and block not in meta.preserved_blocks:
            meta.preserved_blocks.append(block)

    # Extract badges
    for match in BADGE_PATTERN.finditer(content):
        badge = match.group(0).strip()
        if badge not in meta.badges:
            meta.badges.append(badge)

    # Extract non-badge images
    badge_blob = "\n".join(meta.badges)
    for match in IMAGE_PATTERN.finditer(content):
        full = match.group(0).strip()
        if full not in badge_blob and full not in meta.images:
            meta.images.append(full)

    # Extract external links (excluding badges)
    for match in LINK_PATTERN.finditer(content):
        full = match.group(0).strip()
        if full not in badge_blob and full not in meta.links:
            meta.links.append(full)

    # Split into headings/sections (ignoring headings inside code fences)
    current_heading = ""
    current_level = 0
    current_lines: list[str] = []
    in_fence = False

    def _flush() -> None:
        if not current_heading:
            return
        body = "\n".join(current_lines).strip()
        sec = ReadmeSection(level=current_level, heading=current_heading, body=body)
        meta.sections.append(sec)
        lower_h = current_heading.lower()
        if any(kw in lower_h for kw in PRESERVED_SECTION_KEYWORDS) and body:
            meta.preserved_sections.append(sec)

    for line in content.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
        if not in_fence:
            h_match = re.match(r"^(#{1,4})\s+(.+?)\s*$", line)
            if h_match:
                if current_heading:
                    _flush()
                elif not meta.title and len(h_match.group(1)) == 1:
                    meta.title = h_match.group(2).strip()
                current_level = len(h_match.group(1))
                current_heading = h_match.group(2).strip()
                if current_level == 1 and not meta.title:
                    meta.title = current_heading
                current_lines = []
                continue
        current_lines.append(line)

    _flush()
    return meta
