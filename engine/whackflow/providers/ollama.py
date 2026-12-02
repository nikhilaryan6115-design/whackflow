"""Local Ollama provider implementation."""

from __future__ import annotations

import httpx

from whackflow.models import ProviderConfig
from whackflow.providers.base import LLMProvider, LLMProviderError


class OllamaProvider(LLMProvider):
    """Communicates with a local or remote Ollama daemon via HTTP."""

    name = "ollama"

    def __init__(self, config: ProviderConfig) -> None:
        self.config = config
        self.base_url = (config.base_url or "http://127.0.0.1:11434").rstrip("/")
        self.model = config.model or "llama3.1"

    def is_available(self) -> bool:
        try:
            with httpx.Client(timeout=1.5) as client:
                resp = client.get(f"{self.base_url}/api/tags")
                return resp.status_code == 200
        except httpx.HTTPError:
            return False

    def complete_text(self, system_prompt: str, user_prompt: str) -> str:
        payload = {
            "model": self.model,
            "stream": False,
            "options": {"temperature": self.config.temperature},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        try:
            with httpx.Client(timeout=self.config.timeout_seconds) as client:
                resp = client.post(f"{self.base_url}/api/chat", json=payload)
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPError as exc:
            raise LLMProviderError(f"Ollama request failed: {exc}") from exc

        message = data.get("message") or {}
        content = message.get("content")
        if not isinstance(content, str) or not content.strip():
            raise LLMProviderError("Ollama returned an empty message payload.")
        return content.strip()
