"""OpenAI-compatible HTTP chat completions provider."""

from __future__ import annotations

import os

import httpx

from whackflow.models import ProviderConfig
from whackflow.providers.base import LLMProvider, LLMProviderError


class OpenAICompatibleProvider(LLMProvider):
    """Supports OpenAI and OpenAI-compatible endpoints (Groq, OpenRouter, vLLM, LM Studio)."""

    name = "openai"

    def __init__(self, config: ProviderConfig) -> None:
        self.config = config
        self.base_url = (config.base_url or "https://api.openai.com/v1").rstrip("/")
        self.model = config.model or "gpt-4o-mini"
        self.api_key_env = config.api_key_env or "OPENAI_API_KEY"

    def _api_key(self) -> str:
        return os.environ.get(self.api_key_env, "").strip()

    def is_available(self) -> bool:
        if self.config.base_url and not self.config.base_url.startswith("https://api.openai.com"):
            return True
        return bool(self._api_key())

    def complete_text(self, system_prompt: str, user_prompt: str) -> str:
        api_key = self._api_key()
        if not api_key and self.base_url.startswith("https://api.openai.com"):
            raise LLMProviderError(f"Missing environment variable: {self.api_key_env}")

        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        payload = {
            "model": self.model,
            "temperature": self.config.temperature,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        try:
            with httpx.Client(timeout=self.config.timeout_seconds) as client:
                resp = client.post(
                    f"{self.base_url}/chat/completions",
                    headers=headers,
                    json=payload,
                )
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPError as exc:
            raise LLMProviderError(f"OpenAI-compatible request failed: {exc}") from exc

        choices = data.get("choices") or []
        if not choices:
            raise LLMProviderError("OpenAI-compatible provider returned no choices.")
        content = (choices[0].get("message") or {}).get("content", "")
        if not isinstance(content, str) or not content.strip():
            raise LLMProviderError("OpenAI-compatible provider returned empty content.")
        return content.strip()
