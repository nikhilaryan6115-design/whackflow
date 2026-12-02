"""Hybrid AI + rule-based commit classification orchestrator."""

from __future__ import annotations

import re

from whackflow.classifier.diff_parser import ParsedDiff, parse_unified_diff
from whackflow.classifier.rules import RuleBasedCommitClassifier
from whackflow.config import load_config
from whackflow.git_integration.git_ops import (
    get_staged_diff,
    get_staged_name_status,
    get_staged_numstat,
)
from whackflow.models import (
    CategoryCandidate,
    CommitClassification,
    CommitPrefix,
    PREFIX_DEFINITIONS,
    WhackflowConfig,
)
from whackflow.providers.base import LLMProviderError
from whackflow.providers.factory import build_provider

SYSTEM_PROMPT = """You are WHACKFLOW Commit Intelligence.
Classify the staged Git diff into one primary prefix and optional secondary prefixes.
Allowed prefixes ONLY:
- whack: New features
- unbreak: Bug fixes
- polish: UI/UX improvements
- brainwave: AI/ML implementations
- experiment: Experiments and prototypes
- blueprint: Architecture and refactoring
- scribble: Documentation
- tune: Performance improvements
- checkpoint: Testing and validation

Return valid JSON only with keys:
{
  "prefix": "<one of the 9 exact prefixes>",
  "description": "<lowercase concise imperative description under 72 chars, no prefix>",
  "confidence": <float 0.0 to 1.0>,
  "reasoning": ["<reason 1>", "<reason 2>"],
  "candidates": [{"prefix": "<prefix>", "score": <float 0..1>, "reasons": ["..."]}],
  "ambiguous": <boolean>
}
Never invent files or symbols not present in the diff."""


class CommitClassifierService:
    """Classifies staged diffs using configured LLM provider with rule-based fallback."""

    def __init__(self) -> None:
        self._rule_classifier = RuleBasedCommitClassifier()

    def classify_repo(
        self,
        repo_path: str,
        config: WhackflowConfig | None = None,
        override_provider: str | None = None,
    ) -> CommitClassification:
        """Extract staged diff from a Git repository and classify it."""
        cfg = config or load_config(repo_path)
        if override_provider:
            cfg = cfg.model_copy(
                update={"ai": cfg.ai.model_copy(update={"provider": override_provider})}
            )
        diff_text = get_staged_diff(repo_path)
        status_map = get_staged_name_status(repo_path)
        numstat = get_staged_numstat(repo_path)
        parsed = parse_unified_diff(diff_text, status_map=status_map, numstat=numstat)
        return self.classify_parsed_diff(parsed, cfg)

    def classify_raw_diff(
        self,
        diff_text: str,
        config: WhackflowConfig | None = None,
    ) -> CommitClassification:
        """Classify a raw unified diff string."""
        cfg = config or WhackflowConfig()
        parsed = parse_unified_diff(diff_text)
        return self.classify_parsed_diff(parsed, cfg)

    def classify_parsed_diff(
        self,
        parsed: ParsedDiff,
        config: WhackflowConfig,
    ) -> CommitClassification:
        """Run rule-based analysis and optionally refine with the configured AI provider."""
        baseline = self._rule_classifier.classify(
            parsed,
            ambiguity_threshold=config.commit.ambiguity_threshold,
            max_desc_len=config.commit.max_description_length,
        )

        if not parsed.files:
            return baseline

        provider = build_provider(config.ai)
        if provider is None:
            return baseline

        try:
            user_prompt = self._build_prompt(parsed, baseline)
            data = provider.complete_json(SYSTEM_PROMPT, user_prompt)
            return self._merge_ai_result(data, parsed, baseline, provider.name, config)
        except (LLMProviderError, ValueError, KeyError, TypeError) as exc:
            return baseline.model_copy(
                update={
                    "fallback_reason": f"AI provider '{provider.name}' unavailable or failed ({exc}); used rule-based classifier."
                }
            )

    def _build_prompt(self, parsed: ParsedDiff, baseline: CommitClassification) -> str:
        files_summary = "\n".join(
            f"- [{f.status}] {f.path} (+{f.additions}/-{f.deletions}, {f.language}) {f.summary}"
            for f in parsed.files[:25]
        )
        diff_excerpt = parsed.raw_diff[:6000]
        return (
            f"Changed files:\n{files_summary}\n\n"
            f"Heuristic candidates: {[(c.prefix.value, c.score) for c in baseline.candidates]}\n\n"
            f"Unified diff excerpt:\n{diff_excerpt}"
        )

    def _merge_ai_result(
        self,
        data: dict,
        parsed: ParsedDiff,
        baseline: CommitClassification,
        provider_name: str,
        config: WhackflowConfig,
    ) -> CommitClassification:
        raw_prefix = str(data.get("prefix", "")).strip().lower()
        prefix = CommitPrefix(raw_prefix)
        raw_desc = str(data.get("description", "")).strip()
        # Strip accidental prefix duplication
        for p in CommitPrefix:
            if raw_desc.lower().startswith(f"{p.value}:"):
                raw_desc = raw_desc[len(p.value) + 1 :].strip()
                break
        clean_desc = re.sub(r"\s+", " ", raw_desc).strip().rstrip(".")
        if not clean_desc:
            clean_desc = baseline.description
        max_len = config.commit.max_description_length
        if len(clean_desc) > max_len:
            clean_desc = clean_desc[: max_len - 3].rstrip() + "..."

        confidence = float(data.get("confidence", baseline.confidence))
        confidence = max(0.0, min(1.0, round(confidence, 2)))

        reasoning = [str(r).strip() for r in (data.get("reasoning") or []) if str(r).strip()]
        if not reasoning:
            reasoning = baseline.reasoning

        candidates: list[CategoryCandidate] = []
        for item in data.get("candidates") or []:
            if not isinstance(item, dict):
                continue
            try:
                cp = CommitPrefix(str(item.get("prefix", "")).strip().lower())
                sc = max(0.0, min(1.0, round(float(item.get("score", 0.5)), 3)))
                rs = [str(x) for x in (item.get("reasons") or []) if str(x).strip()]
                candidates.append(CategoryCandidate(prefix=cp, score=sc, reasons=rs))
            except Exception:
                continue

        if not candidates:
            candidates = baseline.candidates

        ambiguous = bool(data.get("ambiguous", baseline.ambiguous))
        if prefix not in PREFIX_DEFINITIONS:
            raise ValueError(f"Unsupported prefix: {prefix}")

        return CommitClassification(
            prefix=prefix,
            description=clean_desc,
            message=f"{prefix.value}: {clean_desc}",
            confidence=confidence,
            reasoning=reasoning[:5],
            candidates=candidates[:4],
            ambiguous=ambiguous,
            files_analyzed=parsed.files,
            total_additions=parsed.total_additions,
            total_deletions=parsed.total_deletions,
            source="ai",
            provider_used=provider_name,
        )
