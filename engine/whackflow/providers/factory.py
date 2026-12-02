"""Provider factory and fallback resolution."""

from __future__ import annotations

from whackflow.models import ProviderConfig, ProviderType
from whackflow.providers.anthropic_provider import AnthropicProvider
from whackflow.providers.base import LLMProvider
from whackflow.providers.gemini_provider import GeminiProvider
from whackflow.providers.ollama import OllamaProvider
from whackflow.providers.openai_compat import OpenAICompatibleProvider


def build_provider(config: ProviderConfig) -> LLMProvider | None:
    """Return a configured LLMProvider instance, or None for deterministic rule-based mode."""
    ptype = config.provider

    if ptype == ProviderType.RULE_BASED:
        return None
    if ptype == ProviderType.OLLAMA:
        return OllamaProvider(config)
    if ptype == ProviderType.OPENAI:
        return OpenAICompatibleProvider(config)
    if ptype == ProviderType.ANTHROPIC:
        return AnthropicProvider(config)
    if ptype == ProviderType.GEMINI:
        return GeminiProvider(config)

    # AUTO mode: prefer explicit API keys if present, otherwise local Ollama if reachable.
    for candidate_cls, default_model in (
        (GeminiProvider, "gemini-2.0-flash"),
        (OpenAICompatibleProvider, "gpt-4o-mini"),
        (AnthropicProvider, "claude-3-5-haiku-latest"),
        (OllamaProvider, config.model or "llama3.1"),
    ):
        cfg = config.model_copy(update={"model": config.model if ptype != ProviderType.AUTO else default_model})
        if candidate_cls is OllamaProvider:
            cfg = config
        instance = candidate_cls(cfg)
        if instance.is_available():
            return instance

    return None
