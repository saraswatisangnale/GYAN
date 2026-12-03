"""Integration tests: conversation lifecycle over HTTP, including SSE streaming."""

import pytest
from sqlalchemy import select

from app.db import session_scope
from app.models import Message, UsageRecord
from app.providers import ProviderError

from .conftest import new_conversation, parse_sse, register, send

pytestmark = pytest.mark.integration


@pytest.fixture
def conv(client):
    register(client)
    return new_conversation(client)


def test_send_streams_events_and_persists(client, conv, provider):
    r = send(client, conv, "What is 2+2?")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
    events = parse_sse(r.text)
    names = [e[0] for e in events]
    assert names == ["user_message", "assistant_started", "delta", "delta", "delta", "done"]
    assert "".join(d["text"] for n, d in events if n == "delta") == "Hello world"
    done = events[-1][1]["message"]
    assert done["status"] == "complete" and done["content"] == "Hello world"
    assert done["input_tokens"] == 11 and done["output_tokens"] == 7

    detail = client.get(f"/api/conversations/{conv}").json()
    assert [(m["role"], m["status"]) for m in detail["messages"]] == [("user", "complete"), ("assistant", "complete")]
    assert detail["title"] == "What is 2+2?"  # auto-titled from first message
    assert provider.calls[0][-1].content == "What is 2+2?"
    with session_scope() as db:
        usage = db.scalar(select(UsageRecord))
        assert usage.input_tokens == 11 and usage.model == "scripted-test-model"


def test_history_sent_to_provider_includes_previous_turns(client, conv, provider):
    send(client, conv, "first")
    send(client, conv, "second")
    roles = [(t.role, t.content) for t in provider.calls[-1]]
    assert roles == [("user", "first"), ("assistant", "Hello world"), ("user", "second")]


def test_idempotent_client_message_id(client, conv):
    assert send(client, conv, "once", cmid="fixed-id-123").status_code == 200
    r = send(client, conv, "once", cmid="fixed-id-123")
    assert r.status_code == 409 and r.json()["error"]["code"] == "duplicate_message"
    assert len(client.get(f"/api/conversations/{conv}").json()["messages"]) == 2


def test_provider_error_is_persisted_and_streamed(client, conv, provider):
    provider.error = ProviderError("provider_rate_limited", "The Claude API rate limit was hit.", True)
    provider.error_after = 2
    events = parse_sse(send(client, conv, "hi").text)
    assert events[-1][0] == "error" and events[-1][1]["code"] == "provider_rate_limited"
    msgs = client.get(f"/api/conversations/{conv}").json()["messages"]
    assert msgs[-1]["status"] == "error" and msgs[-1]["error_code"] == "provider_rate_limited"
    assert msgs[-1]["content"] == "Hello "  # partial text kept, clearly marked as error
    # A failed reply is not sent back to the provider as if it were a real answer.
    provider.error = None
    send(client, conv, "again")
    assert [t.role for t in provider.calls[-1]] == ["user", "user"]


def test_stream_without_completion_is_an_error(client, conv, provider, monkeypatch):
    async def truncated(system, turns):
        from app.providers import TextDelta
        yield TextDelta("partial")
    monkeypatch.setattr(provider, "stream", truncated)
    events = parse_sse(send(client, conv, "hi").text)
    assert events[-1][0] == "error" and events[-1][1]["code"] == "provider_incomplete"


def test_regenerate_supersedes_last_answer(client, conv, provider):
    send(client, conv, "question")
    provider.deltas = ["second", " answer"]
    events = parse_sse(client.post(f"/api/conversations/{conv}/regenerate").text)
    assert [e[0] for e in events][0] == "assistant_started"  # no new user message
    msgs = client.get(f"/api/conversations/{conv}").json()["messages"]
    assert [m["content"] for m in msgs] == ["question", "second answer"]
    with session_scope() as db:
        old = db.scalars(select(Message).where(Message.superseded_at.is_not(None))).all()
        assert [m.content for m in old] == ["Hello world"]  # kept for audit, hidden from view


def test_regenerate_with_no_user_message_is_409(client, conv):
    r = client.post(f"/api/conversations/{conv}/regenerate")
    assert r.status_code == 409 and r.json()["error"]["code"] == "nothing_to_regenerate"


def test_edit_user_message_supersedes_following_turns(client, conv, provider):
    send(client, conv, "original question")
    send(client, conv, "follow up")
    first_user = client.get(f"/api/conversations/{conv}").json()["messages"][0]["id"]
    r = client.patch(f"/api/messages/{first_user}", json={"content": "edited question"})
    assert r.status_code == 200
    msgs = r.json()["messages"]
    assert [(m["role"], m["content"]) for m in msgs] == [("user", "edited question")]
    assert msgs[0]["edited_at"] is not None
    events = parse_sse(client.post(f"/api/conversations/{conv}/regenerate").text)
    assert events[-1][0] == "done"
    assert [t.content for t in provider.calls[-1]] == ["edited question"]


def test_assistant_messages_are_not_editable(client, conv):
    send(client, conv, "q")
    assistant = client.get(f"/api/conversations/{conv}").json()["messages"][1]["id"]
    r = client.patch(f"/api/messages/{assistant}", json={"content": "fake answer"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "not_editable"


def test_message_length_limit(client, conv, settings):
    r = send(client, conv, "x" * (settings.max_message_chars + 1))
    assert r.status_code == 422 and r.json()["error"]["code"] == "message_too_long"


def test_message_rate_limit(app, client, conv):
    app.state.message_limiter.limit = 2
    app.state.message_limiter.reset()
    codes = [send(client, conv, f"m{i}").status_code for i in range(3)]
    assert codes == [200, 200, 429]


def test_search_escapes_like_wildcards(client, conv):
    send(client, conv, "discount is 50% today")
    other = new_conversation(client)
    send(client, other, "nothing special here")
    hits = client.get("/api/conversations/search", params={"q": "%"}).json()
    assert [h["conversation_id"] for h in hits] == [conv]
    assert "50%" in hits[0]["snippet"]
    assert client.get("/api/conversations/search", params={"q": "_"}).json() == []


def test_rename_and_delete_conversation(client, conv):
    assert client.patch(f"/api/conversations/{conv}", json={"title": "Renamed"}).json()["title"] == "Renamed"
    send(client, conv, "hello")
    assert client.delete(f"/api/conversations/{conv}").status_code == 204
    assert client.get(f"/api/conversations/{conv}").status_code == 404
    with session_scope() as db:
        assert db.scalars(select(Message)).all() == []


def test_cancel_endpoint_rejects_finished_message(client, conv):
    send(client, conv, "q")
    assistant = client.get(f"/api/conversations/{conv}").json()["messages"][1]["id"]
    r = client.post(f"/api/messages/{assistant}/cancel")
    assert r.status_code == 409 and r.json()["error"]["code"] == "not_streaming"


def test_health_and_meta(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    assert client.get("/api/health/ready").json()["database"] == "ok"
    meta = client.get("/api/meta").json()
    assert meta["provider"] == "scripted-test" and meta["is_language_model"] is False


def test_error_envelope_and_request_id(client):
    r = client.get("/api/does-not-exist")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
    assert r.headers.get("x-request-id")
