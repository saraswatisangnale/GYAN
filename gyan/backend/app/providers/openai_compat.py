"""Provider for OpenAI-compatible chat-completions APIs (used for Groq's free tier).

* Talks plain HTTP via ``httpx`` to ``{base_url}/chat/completions`` with ``stream: true``
  and parses the server-sent events (``data: {...}`` lines, terminated by ``data: [DONE]``).
* The API key is passed in and only placed in the ``Authorization`` header; it is never
  logged or included in error messages.
* Token usage is read from the final chunk if the server sends it (``usage`` or Groq's
  ``x_groq.usage``); if absent, 0 is recorded rather than a guess.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator

import httpx

from .base import ChatTurn, Completion, ProviderError, StreamItem, TextDelta


def _merge_same_role(turns: list[ChatTurn]) -> list[dict]:
    out: list[dict] = []
    for t in turns:
        if out and out[-1]["role"] == t.role:
            out[-1]["content"] += "\n\n" + t.content
        else:
            out.append({"role": t.role, "content": t.content})
    return out


def _error_detail(body: bytes) -> str:
    """Pull the human-readable message out of an OpenAI-style error body, if any."""
    try:
        msg = json.loads(body).get("error", {}).get("message", "")
    except (ValueError, AttributeError):
        return ""
    return str(msg)[:300]


def map_status_error(status: int, body: bytes, label: str) -> ProviderError:
    detail = _error_detail(body)
    if status in (401, 403):
        return ProviderError("provider_auth", f"The {label} API rejected the API key.")
    if status == 429:
        return ProviderError("provider_rate_limited", f"The {label} API rate limit was hit.", True)
    if status in (400, 404, 413, 422):
        return ProviderError(
            "provider_bad_request", f"The {label} API rejected the request: {detail or status}"
        )
    return ProviderError("provider_unavailable", f"The {label} API returned HTTP {status}.", True)


class OpenAICompatProvider:
    is_language_model = True

    def __init__(
        self,
        *,
        name: str,
        label: str,
        base_url: str,
        model: str,
        api_key: str | None,
        max_tokens: int,
        timeout_s: float,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self.name = name
        self.label = label
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.max_tokens = max_tokens
        self.timeout_s = timeout_s
        self._api_key = api_key
        self._transport = transport
        self.note = f"{label} API, model {model}"

    def request_body(self, system: str, turns: list[ChatTurn]) -> dict:
        messages = [{"role": "system", "content": system}, *_merge_same_role(turns)]
        return {
            "model": self.model,
            "messages": messages,
            "max_tokens": self.max_tokens,
            "stream": True,
        }

    async def stream(self, system: str, turns: list[ChatTurn]) -> AsyncIterator[StreamItem]:
        if not self._api_key:
            raise ProviderError(
                "provider_auth", f"No {self.label} API key is configured (see backend/.env)."
            )
        headers = {"Authorization": f"Bearer {self._api_key}", "Accept": "text/event-stream"}
        model = self.model
        finish_reason: str | None = None
        usage: dict = {}

        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(self.timeout_s, connect=10.0), transport=self._transport
            ) as client:
                async with client.stream(
                    "POST",
                    f"{self.base_url}/chat/completions",
                    headers=headers,
                    json=self.request_body(system, turns),
                ) as resp:
                    if resp.status_code >= 400:
                        raise map_status_error(resp.status_code, await resp.aread(), self.label)
                    async for line in resp.aiter_lines():
                        if not line.startswith("data:"):
                            continue
                        data = line[5:].strip()
                        if data == "[DONE]":
                            break
                        try:
                            chunk = json.loads(data)
                        except ValueError:
                            continue
                        if chunk.get("error"):
                            msg = str(chunk["error"].get("message", ""))[:300]
                            raise ProviderError(
                                "provider_error", f"The {self.label} API reported: {msg}", True
                            )
                        model = chunk.get("model") or model
                        for choice in chunk.get("choices") or []:
                            text = (choice.get("delta") or {}).get("content")
                            if text:
                                yield TextDelta(text)
                            if choice.get("finish_reason"):
                                finish_reason = choice["finish_reason"]
                        usage = chunk.get("usage") or (chunk.get("x_groq") or {}).get("usage") or usage
        except httpx.TimeoutException as exc:
            raise ProviderError("provider_timeout", f"The {self.label} API timed out.", True) from exc
        except httpx.TransportError as exc:
            raise ProviderError(
                "provider_unreachable", f"Could not connect to the {self.label} API.", True
            ) from exc

        yield Completion(
            model=model,
            stop_reason=finish_reason,
            input_tokens=int(usage.get("prompt_tokens") or 0),
            output_tokens=int(usage.get("completion_tokens") or 0),
            served_by_fallback=False,
        )
