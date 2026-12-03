"""Unit tests for provider adapters and small utilities (no network, no API spend)."""

import httpx2
import anthropic
import pytest

from app.providers import ChatTurn, Completion, ProviderError, TextDelta
from app.providers.anthropic_provider import (
    FALLBACK_BETA,
    AnthropicProvider,
    _merge_same_role,
    map_anthropic_error,
)
from app.providers.offline import OfflineEchoProvider
from app.ratelimit import SlidingWindowLimiter


async def test_offline_echo_is_deterministic_and_labelled():
    p = OfflineEchoProvider(delay_s=0)
    turns = [ChatTurn("user", "line one\nline two")]
    items = [i async for i in p.stream("sys", turns)]
    text = "".join(i.text for i in items if isinstance(i, TextDelta))
    assert text == OfflineEchoProvider.render(turns)
    assert "not an AI response" in text and "> line one\n> line two" in text
    assert isinstance(items[-1], Completion) and p.is_language_model is False


def test_merge_same_role():
    turns = [ChatTurn("user", "a"), ChatTurn("user", "b"), ChatTurn("assistant", "c")]
    assert _merge_same_role(turns) == [
        {"role": "user", "content": "a\n\nb"}, {"role": "assistant", "content": "c"}
    ]


def test_anthropic_request_kwargs_with_and_without_fallbacks():
    p = AnthropicProvider("claude-opus-5-5", 16000, "medium", "default", 30, client=object())
    kw = p.request_kwargs("sys", [ChatTurn("user", "hi")])
    assert kw["model"] == "claude-opus-5-5" and kw["output_config"] == {"effort": "medium"}
    assert kw["betas"] == [FALLBACK_BETA] and kw["fallbacks"] == "default"
    assert "thinking" not in kw and "temperature" not in kw
    off = AnthropicProvider("claude-opus-5-5", 16000, "low", "off", 30, client=object())
    kw2 = off.request_kwargs("sys", [ChatTurn("user", "hi")])
    assert "betas" not in kw2 and "fallbacks" not in kw2


def _status_error(cls, code: int):
    req = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
    resp = httpx2.Response(code, request=req, json={"error": {"message": "x"}})
    return cls("x", response=resp, body=None)


@pytest.mark.parametrize("exc_factory, code", [
    (lambda: _status_error(anthropic.AuthenticationError, 401), "provider_auth"),
    (lambda: _status_error(anthropic.RateLimitError, 429), "provider_rate_limited"),
    (lambda: _status_error(anthropic.BadRequestError, 400), "provider_bad_request"),
    (lambda: _status_error(anthropic.InternalServerError, 500), "provider_unavailable"),
    (lambda: anthropic.APITimeoutError(httpx2.Request("POST", "https://x")), "provider_timeout"),
    (lambda: anthropic.APIConnectionError(request=httpx2.Request("POST", "https://x")), "provider_unreachable"),
    (lambda: ValueError("boom"), "provider_error"),
])
def test_error_mapping(exc_factory, code):
    assert map_anthropic_error(exc_factory()).code == code


def test_sliding_window_limiter():
    t = [0.0]
    lim = SlidingWindowLimiter(2, window_s=10, clock=lambda: t[0])
    assert lim.hit("k") is None and lim.hit("k") is None
    assert lim.hit("k") == pytest.approx(10)
    assert lim.hit("other") is None
    t[0] = 10.0
    assert lim.hit("k") is None


# --- SDK contract test: real Anthropic SDK, local mock transport (no network) ----------
_SSE = "".join(
    f"event: {name}\ndata: {data}\n\n"
    for name, data in [
        ("message_start", '{"type":"message_start","message":{"id":"msg_1","type":"message",'
                          '"role":"assistant","model":"claude-opus-5-5","content":[],"stop_reason":null,'
                          '"stop_sequence":null,"usage":{"input_tokens":12,"output_tokens":1}}}'),
        ("content_block_start", '{"type":"content_block_start","index":0,"content_block":{"type":"text","text":""}}'),
        ("content_block_delta", '{"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":"Hel"}}'),
        ("content_block_delta", '{"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":"lo"}}'),
        ("content_block_stop", '{"type":"content_block_stop","index":0}'),
        ("message_delta", '{"type":"message_delta","delta":{"stop_reason":"end_turn","stop_sequence":null},'
                          '"usage":{"output_tokens":5}}'),
        ("message_stop", '{"type":"message_stop"}'),
    ]
)


def _mock_client(handler):
    return anthropic.AsyncAnthropic(
        api_key="test-key-not-real", max_retries=0,
        http_client=anthropic.DefaultAsyncHttpxClient(transport=httpx2.MockTransport(handler)),
    )


async def test_anthropic_provider_against_sdk_with_mock_transport():
    import json as _json
    seen = {}

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen["url"] = str(request.url)
        seen["beta"] = request.headers.get("anthropic-beta")
        seen["body"] = _json.loads(request.content)
        return httpx2.Response(200, headers={"content-type": "text/event-stream"}, content=_SSE.encode())

    p = AnthropicProvider("claude-opus-5-5", 16000, "medium", "default", 30, client=_mock_client(handler))
    items = [i async for i in p.stream("sys", [ChatTurn("user", "hi")])]
    assert [i.text for i in items if isinstance(i, TextDelta)] == ["Hel", "lo"]
    done = items[-1]
    assert isinstance(done, Completion)
    assert (done.model, done.stop_reason, done.input_tokens, done.output_tokens) == ("claude-opus-5-5", "end_turn", 12, 5)
    assert seen["url"].endswith("/v1/messages?beta=true") or "/v1/messages" in seen["url"]
    assert FALLBACK_BETA in (seen["beta"] or "")
    body = seen["body"]
    assert body["fallbacks"] == "default" and body["stream"] is True
    assert body["output_config"] == {"effort": "medium"} and body["system"] == "sys"


async def test_anthropic_provider_maps_http_errors_from_sdk():
    def handler(request):
        return httpx2.Response(401, json={"type": "error", "error": {"type": "authentication_error", "message": "bad key"}})

    p = AnthropicProvider("claude-opus-5-5", 16000, "medium", "off", 30, client=_mock_client(handler))
    from app.providers import ProviderError
    with pytest.raises(ProviderError) as exc:
        [i async for i in p.stream("sys", [ChatTurn("user", "hi")])]
    assert exc.value.code == "provider_auth"


def test_api_key_from_settings_is_passed_to_sdk_and_hidden(monkeypatch):
    from app.config import Settings

    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-not-real")
    s = Settings(_env_file=None)
    assert s.anthropic_api_key.get_secret_value() == "sk-test-not-real"
    assert "sk-test-not-real" not in repr(s)  # never leaks through repr/logs
    p = AnthropicProvider("claude-haiku-5-5", 1000, "low", "off", 30,
                          api_key=s.anthropic_api_key.get_secret_value())
    assert p._get_client().api_key == "sk-test-not-real"


# --- Groq / OpenAI-compatible provider -----------------------------------------------

import json as _json

import httpx as _httpx

from app.providers.openai_compat import OpenAICompatProvider


def _groq(handler, api_key="test-key"):
    return OpenAICompatProvider(
        name="groq", label="Groq", base_url="https://example.test/openai/v1",
        model="llama-3.3-70b-versatile", api_key=api_key, max_tokens=100, timeout_s=5,
        transport=_httpx.MockTransport(handler),
    )


def _sse(*chunks):
    body = "".join(f"data: {_json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n"
    return _httpx.Response(200, text=body, headers={"content-type": "text/event-stream"})


async def _collect(provider):
    return [item async for item in provider.stream("sys", [ChatTurn("user", "hi")])]


async def test_groq_streams_text_and_usage():
    seen = {}

    def handler(request):
        seen["url"] = str(request.url)
        seen["auth"] = request.headers["authorization"]
        seen["body"] = _json.loads(request.content)
        return _sse(
            {"model": "llama-3.3-70b-versatile", "choices": [{"delta": {"content": "Hel"}}]},
            {"choices": [{"delta": {"content": "lo"}, "finish_reason": "stop"}],
             "x_groq": {"usage": {"prompt_tokens": 7, "completion_tokens": 2}}},
        )

    items = await _collect(_groq(handler))
    assert [i.text for i in items if isinstance(i, TextDelta)] == ["Hel", "lo"]
    done = items[-1]
    assert isinstance(done, Completion)
    assert (done.stop_reason, done.input_tokens, done.output_tokens) == ("stop", 7, 2)
    assert seen["url"] == "https://example.test/openai/v1/chat/completions"
    assert seen["auth"] == "Bearer test-key"
    assert seen["body"]["stream"] is True
    assert seen["body"]["messages"][0] == {"role": "system", "content": "sys"}


@pytest.mark.parametrize(
    "status,code", [(401, "provider_auth"), (429, "provider_rate_limited"),
                    (400, "provider_bad_request"), (503, "provider_unavailable")],
)
async def test_groq_http_errors_map_to_codes(status, code):
    def handler(request):
        return _httpx.Response(status, json={"error": {"message": "nope"}})

    with pytest.raises(ProviderError) as ei:
        await _collect(_groq(handler))
    assert ei.value.code == code
    assert "test-key" not in ei.value.message


async def test_groq_without_key_fails_cleanly():
    with pytest.raises(ProviderError) as ei:
        await _collect(_groq(lambda r: _sse(), api_key=None))
    assert ei.value.code == "provider_auth"


async def test_groq_connection_error_is_unreachable():
    def handler(request):
        raise _httpx.ConnectError("boom")

    with pytest.raises(ProviderError) as ei:
        await _collect(_groq(handler))
    assert ei.value.code == "provider_unreachable"
