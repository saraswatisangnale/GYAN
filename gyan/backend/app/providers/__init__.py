"""Provider registry: builds the configured provider once per process."""

from __future__ import annotations

from functools import lru_cache

from ..config import get_settings
from .base import ChatTurn, Completion, LLMProvider, ProviderError, StreamItem, TextDelta

__all__ = [
    "ChatTurn",
    "Completion",
    "LLMProvider",
    "ProviderError",
    "StreamItem",
    "TextDelta",
    "get_provider",
]


@lru_cache
def get_provider() -> LLMProvider:
    s = get_settings()
    if s.llm_provider == "anthropic":
        from .anthropic_provider import AnthropicProvider

        return AnthropicProvider(
            model=s.anthropic_model,
            max_tokens=s.anthropic_max_tokens,
            effort=s.anthropic_effort,
            fallbacks=s.anthropic_fallbacks,
            timeout_s=s.anthropic_timeout_s,
            api_key=s.anthropic_api_key.get_secret_value() if s.anthropic_api_key else None,
        )
    if s.llm_provider == "groq":
        from .openai_compat import OpenAICompatProvider

        return OpenAICompatProvider(
            name="groq",
            label="Groq",
            base_url=s.groq_base_url,
            model=s.groq_model,
            api_key=s.groq_api_key.get_secret_value() if s.groq_api_key else None,
            max_tokens=s.groq_max_tokens,
            timeout_s=s.groq_timeout_s,
        )
    from .offline import OfflineEchoProvider

    return OfflineEchoProvider()
