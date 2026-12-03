"""Claude provider using the official Anthropic Python SDK (async, streaming).

* Credentials are resolved by the SDK itself (``ANTHROPIC_API_KEY`` or an ``ant auth login``
  profile); this module never reads or logs them.
* Uses the beta Messages endpoint so the server-side refusal fallback can be enabled
  (``fallbacks="default"`` with beta ``server-side-fallback-2026-07-01``). Disable with
  ``AETHER_ANTHROPIC_FALLBACKS=off``.
* ``output_config.effort`` is set explicitly; Claude Opus 5.5 defaults to ``medium``.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

import anthropic

from .base import ChatTurn, Completion, ProviderError, StreamItem, TextDelta

FALLBACK_BETA = "server-side-fallback-2026-07-01"


def _merge_same_role(turns: list[ChatTurn]) -> list[dict]:
    """Merge consecutive same-role turns (e.g. after a failed reply) into one message."""
    out: list[dict] = []
    for t in turns:
        if out and out[-1]["role"] == t.role:
            out[-1]["content"] += "\n\n" + t.content
        else:
            out.append({"role": t.role, "content": t.content})
    return out


def map_anthropic_error(exc: Exception) -> ProviderError:
    """Most-specific-first mapping of SDK exceptions to stable AETHER error codes."""
    if isinstance(exc, (anthropic.AuthenticationError, anthropic.PermissionDeniedError)):
        return ProviderError("provider_auth", "The Claude API rejected the credentials.")
    if isinstance(exc, anthropic.RateLimitError):
        return ProviderError("provider_rate_limited", "The Claude API rate limit was hit.", True)
    if isinstance(exc, anthropic.BadRequestError):
        return ProviderError("provider_bad_request", f"The Claude API rejected the request: {exc.message}")
    if isinstance(exc, anthropic.APIStatusError):
        return ProviderError(
            "provider_unavailable", f"The Claude API returned HTTP {exc.status_code}.", True
        )
    if isinstance(exc, anthropic.APITimeoutError):
        return ProviderError("provider_timeout", "The Claude API request timed out.", True)
    if isinstance(exc, anthropic.APIConnectionError):
        return ProviderError("provider_unreachable", "Could not connect to the Claude API.", True)
    if isinstance(exc, anthropic.AnthropicError):
        # Includes missing credentials detected client-side.
        return ProviderError("provider_auth", f"Claude client error: {exc}")
    return ProviderError("provider_error", "Unexpected provider failure.")


class AnthropicProvider:
    name = "anthropic"
    is_language_model = True

    def __init__(
        self,
        model: str,
        max_tokens: int,
        effort: str,
        fallbacks: str,
        timeout_s: float,
        client: anthropic.AsyncAnthropic | None = None,
        api_key: str | None = None,
    ):
        self._api_key = api_key
        self.model = model
        self.max_tokens = max_tokens
        self.effort = effort
        self.fallbacks = fallbacks
        self.timeout_s = timeout_s
        self._client = client
        self.note = f"Claude API, model {model}, effort {effort}"

    def _get_client(self) -> anthropic.AsyncAnthropic:
        if self._client is None:
            try:
                kwargs: dict = {"timeout": self.timeout_s, "max_retries": 2}
                if self._api_key:
                    kwargs["api_key"] = self._api_key
                self._client = anthropic.AsyncAnthropic(**kwargs)
            except anthropic.AnthropicError as exc:
                raise map_anthropic_error(exc) from exc
        return self._client

    def request_kwargs(self, system: str, turns: list[ChatTurn]) -> dict:
        kwargs: dict = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "system": system,
            "messages": _merge_same_role(turns),
            "output_config": {"effort": self.effort},
        }
        if self.fallbacks == "default":
            kwargs["betas"] = [FALLBACK_BETA]
            kwargs["fallbacks"] = "default"
        return kwargs

    async def stream(self, system: str, turns: list[ChatTurn]) -> AsyncIterator[StreamItem]:
        client = self._get_client()
        try:
            async with client.beta.messages.stream(**self.request_kwargs(system, turns)) as stream:
                async for text in stream.text_stream:
                    yield TextDelta(text)
                final = await stream.get_final_message()
        except anthropic.AnthropicError as exc:
            raise map_anthropic_error(exc) from exc

        iterations = getattr(final.usage, "iterations", None) or []
        used_fallback = any(getattr(i, "type", None) == "fallback_message" for i in iterations)
        yield Completion(
            model=final.model,
            stop_reason=final.stop_reason,
            input_tokens=final.usage.input_tokens or 0,
            output_tokens=final.usage.output_tokens or 0,
            served_by_fallback=used_fallback,
        )
