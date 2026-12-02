"""Anthropic Messages API provider."""

from __future__ import annotations

import os

import httpx

from whackflow.models import ProviderConfig
from whackflow.providers.base import LLMProvider, LLMProviderError


class AnthropicProvider(LLMProvider):
    """Anthropic Claude API adapter."""

    name = "anthropic"

    def __init__(self, config: ProviderConfig) -> None:
        self.config = config
        self.base_url = (config.base_url or "https://api.anthropic.com/v1").rstrip("/")
        self.model = config.model or "claude-3-5-haiku-latest"
        self.api_key_env = config.api_key_env or "ANTHROPIC_API_KEY"

    def _api_key(self) -> str:
        return os.environ.get(self.api_key_env, "").strip()

    def is_available(self) -> bool:
        return bool(self._api_key())

    def complete_text(self, system_prompt: str, user_prompt: str) -> str:
        api_key = self._api_key()
        if not api_key:
            raise LLMProviderError(f"Missing environment variable: {self.api_key_env}")

        headers = {
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        payload = {
            "model": self.model,
            "max_tokens": 2048,
            "temperature": self.config.temperature,
            "system": system_prompt,
            "messages": [{"role": "user", "content": user_prompt}],
        }
        try:
            with httpx.Client(timeout=self.config.timeout_seconds) as client:
                resp = client.post(
                    f"{self.base_url}/messages",
                    headers=headers,
                    json=payload,
                )
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPError as exc:
            raise LLMProviderError(f"Anthropic request failed: {exc}") from exc

        blocks = data.get("content") or []
        texts = [b.get("text", "") for b in blocks if isinstance(b, dict) and b.get("type") == "text"]
        combined = "\n".join(t for t in texts if t).strip()
        if not combined:
            raise LLMProviderError("Anthropic returned empty content.")
        return combined
