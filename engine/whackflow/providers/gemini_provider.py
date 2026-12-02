"""Google Gemini REST API provider."""

from __future__ import annotations

import os

import httpx

from whackflow.models import ProviderConfig
from whackflow.providers.base import LLMProvider, LLMProviderError


class GeminiProvider(LLMProvider):
    """Google Gemini API adapter using REST."""

    name = "gemini"

    def __init__(self, config: ProviderConfig) -> None:
        self.config = config
        self.base_url = (
            config.base_url or "https://generativelanguage.googleapis.com/v1beta"
        ).rstrip("/")
        self.model = config.model or "gemini-2.0-flash"
        self.api_key_env = config.api_key_env or "GEMINI_API_KEY"

    def _api_key(self) -> str:
        return (
            os.environ.get(self.api_key_env, "").strip()
            or os.environ.get("GOOGLE_API_KEY", "").strip()
        )

    def is_available(self) -> bool:
        return bool(self._api_key())

    def complete_text(self, system_prompt: str, user_prompt: str) -> str:
        api_key = self._api_key()
        if not api_key:
            raise LLMProviderError(
                f"Missing environment variable: {self.api_key_env} or GOOGLE_API_KEY"
            )

        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {"temperature": self.config.temperature},
        }
        url = f"{self.base_url}/models/{self.model}:generateContent?key={api_key}"
        try:
            with httpx.Client(timeout=self.config.timeout_seconds) as client:
                resp = client.post(url, json=payload)
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPError as exc:
            raise LLMProviderError(f"Gemini request failed: {exc}") from exc

        candidates = data.get("candidates") or []
        if not candidates:
            raise LLMProviderError("Gemini returned no candidates.")
        parts = ((candidates[0].get("content") or {}).get("parts")) or []
        text = "\n".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
        if not text:
            raise LLMProviderError("Gemini returned empty content.")
        return text
