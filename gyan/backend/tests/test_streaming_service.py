"""Service-level tests for cancellation, disconnects and crash recovery.

These drive ``stream_reply`` directly so we can interleave a cancel request or a client
disconnect at an exact point in the stream (hard to do deterministically over HTTP).
"""

import asyncio

import pytest
from sqlalchemy import select

from app.db import session_scope
from app.models import Message
from app.services import chat

from .conftest import new_conversation, register

pytestmark = pytest.mark.integration


@pytest.fixture
def prepared(client, settings, provider):
    register(client)
    conv = new_conversation(client)
    user_id = client.get("/api/auth/me").json()["id"]
    return chat.prepare_send(settings, provider, user_id, conv, "long question", "cmid-stream-01")


def _message(mid: str) -> Message:
    with session_scope() as db:
        return db.get(Message, mid)


async def test_cancel_registry_stops_stream_and_keeps_partial(settings, provider, prepared):
    provider.gate = asyncio.Event()
    gen = chat.stream_reply(settings, provider, prepared)
    seen = []
    async for chunk in gen:
        seen.append(chunk)
        if chunk.startswith("event: delta"):
            assert _message(prepared.assistant_id).status == "streaming"
            assert chat.cancel_registry.cancel(prepared.assistant_id)
            provider.gate.set()
    assert seen[-1].startswith("event: done")
    msg = _message(prepared.assistant_id)
    assert msg.status == "cancelled" and msg.content == "Hello"


async def test_client_disconnect_persists_cancelled(settings, provider, prepared):
    provider.gate = asyncio.Event()  # never released: simulates a slow model
    gen = chat.stream_reply(settings, provider, prepared)
    async for chunk in gen:
        if chunk.startswith("event: delta"):
            break
    await gen.aclose()  # what Starlette does when the client goes away
    msg = _message(prepared.assistant_id)
    assert msg.status == "cancelled" and msg.content == "Hello"
    assert chat.cancel_registry.cancel(prepared.assistant_id) is False  # cleaned up


async def test_second_send_while_streaming_is_rejected(settings, provider, prepared):
    with pytest.raises(chat.ApiError) as exc:
        chat.prepare_send(settings, provider, prepared.user_id, prepared.conversation_id, "again", "cmid-stream-02")
    assert exc.value.code == "reply_in_progress"


def test_startup_recovery_marks_stale_streams(prepared):
    assert chat.fail_interrupted_streams() == 1
    msg = _message(prepared.assistant_id)
    assert msg.status == "error" and msg.error_code == "interrupted"
    with session_scope() as db:
        assert db.scalars(select(Message).where(Message.status == "streaming")).all() == []
