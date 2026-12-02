"""Abstract provider-independent AI interface."""

from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from typing import Any


class LLMProviderError(RuntimeError):
    """Raised when an AI provider is unavailable, times out, or returns invalid data."""


class LLMProvider(ABC):
    """Provider-independent LLM interface for WHACKFLOW."""

    name: str = "base"

    @abstractmethod
    def is_available(self) -> bool:
        """Return True if the provider appears configured/reachable."""

    @abstractmethod
    def complete_text(self, system_prompt: str, user_prompt: str) -> str:
        """Generate a text completion for the given prompts."""

    def complete_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        """Generate a JSON object response, extracting fenced JSON if necessary."""
        raw = self.complete_text(system_prompt, user_prompt).strip()
        return extract_json_object(raw)


def extract_json_object(raw: str) -> dict[str, Any]:
    """Parse a JSON object from raw LLM output, tolerating markdown code fences."""
    if not raw:
        raise LLMProviderError("Empty response from AI provider.")

    cleaned = raw.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    elif not cleaned.startswith("{"):
        brace_match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if brace_match:
            cleaned = brace_match.group(0)

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise LLMProviderError(f"Malformed JSON from AI provider: {exc}") from exc

    if not isinstance(parsed, dict):
        raise LLMProviderError("AI provider JSON response must be an object.")
    return parsed
