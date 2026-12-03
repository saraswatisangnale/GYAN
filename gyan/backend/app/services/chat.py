"""Chat orchestration: turn preparation, streaming, cancellation and persistence.

Lifecycle of one reply
----------------------
1. ``prepare_*`` (sync, one transaction): validate ownership/state, insert the user
   message (for sends) and an assistant *placeholder* with ``status="streaming"``,
   and snapshot the history to send to the provider.
2. ``stream_reply`` (async generator): relays provider deltas as SSE events.
3. ``_finalize`` (sync, one transaction) runs exactly once, whatever happened:
   ``complete`` | ``cancelled`` (partial text kept) | ``error`` (code + message kept).

All pre-stream failures (404/409/429/422) are raised before the HTTP response starts,
so they arrive as normal JSON errors rather than half-open event streams.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from starlette.concurrency import run_in_threadpool

from ..config import Settings
from ..db import session_scope
from ..errors import ApiError, not_found
from ..logging_setup import log_event
from ..models import Conversation, Message, UsageRecord
from ..providers import ChatTurn, Completion, LLMProvider, ProviderError, TextDelta
from ..schemas import MessageOut

log = logging.getLogger("aether.chat")

DEFAULT_TITLE = "New conversation"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n"


# --- cancellation registry --------------------------------------------------------------
class CancelRegistry:
    """Maps in-flight assistant message ids to cancel events (per process)."""

    def __init__(self) -> None:
        self._events: dict[str, asyncio.Event] = {}

    def register(self, message_id: str) -> asyncio.Event:
        ev = asyncio.Event()
        self._events[message_id] = ev
        return ev

    def cancel(self, message_id: str) -> bool:
        ev = self._events.get(message_id)
        if ev is None:
            return False
        ev.set()
        return True

    def discard(self, message_id: str) -> None:
        self._events.pop(message_id, None)


cancel_registry = CancelRegistry()


# --- preparation ----------------------------------------------------------------------
@dataclass
class PreparedTurn:
    conversation_id: str
    user_id: str
    assistant_id: str
    turns: list[ChatTurn]
    history_truncated: bool
    user_message: MessageOut | None = None


def _active_messages(db, conversation_id: str) -> list[Message]:
    return list(
        db.scalars(
            select(Message)
            .where(Message.conversation_id == conversation_id, Message.superseded_at.is_(None))
            .order_by(Message.seq)
        )
    )


def _history(messages: list[Message], limit: int) -> tuple[list[ChatTurn], bool]:
    # Only completed content goes to the provider; cancelled/error replies are skipped
    # (the provider adapter merges any resulting consecutive user turns).
    usable = [m for m in messages if m.status == "complete" and m.content]
    truncated = len(usable) > limit
    usable = usable[-limit:]
    # The provider API expects the conversation to start with a user turn.
    while usable and usable[0].role != "user":
        usable = usable[1:]
        truncated = True
    return [ChatTurn(role=m.role, content=m.content) for m in usable], truncated


def _owned_conversation(db, user_id: str, conversation_id: str) -> Conversation:
    conv = db.scalar(
        select(Conversation).where(Conversation.id == conversation_id, Conversation.owner_id == user_id)
    )
    if conv is None:
        raise not_found("Conversation")
    return conv


def _ensure_idle(messages: list[Message]) -> None:
    if any(m.status == "streaming" for m in messages):
        raise ApiError(409, "reply_in_progress", "A reply is already being generated")


def _next_seq(db, conversation_id: str) -> int:
    current = db.scalar(select(func.max(Message.seq)).where(Message.conversation_id == conversation_id))
    return (current or 0) + 1


def _placeholder(conv: Conversation, seq: int, provider: LLMProvider) -> Message:
    return Message(
        conversation_id=conv.id, seq=seq, role="assistant", content="",
        status="streaming", provider=provider.name, model=provider.model,
    )


def prepare_send(
    settings: Settings, provider: LLMProvider, user_id: str, conversation_id: str,
    content: str, client_message_id: str,
) -> PreparedTurn:
    if len(content) > settings.max_message_chars:
        raise ApiError(422, "message_too_long", f"Messages are limited to {settings.max_message_chars} characters")
    if not content.strip():
        raise ApiError(422, "empty_message", "Message is empty")
    try:
        with session_scope() as db:
            conv = _owned_conversation(db, user_id, conversation_id)
            dup = db.scalar(
                select(Message.id).where(
                    Message.conversation_id == conv.id, Message.client_message_id == client_message_id
                )
            )
            if dup:
                raise ApiError(409, "duplicate_message", "This message was already submitted")
            active = _active_messages(db, conv.id)
            _ensure_idle(active)
            seq = _next_seq(db, conv.id)
            user_msg = Message(
                conversation_id=conv.id, seq=seq, role="user", content=content,
                status="complete", client_message_id=client_message_id, completed_at=_now(),
            )
            assistant = _placeholder(conv, seq + 1, provider)
            db.add_all([user_msg, assistant])
            if conv.title == DEFAULT_TITLE and not active:
                conv.title = (content.strip().splitlines()[0][:60]).strip() or DEFAULT_TITLE
            conv.updated_at = _now()
            db.flush()
            turns, truncated = _history(active + [user_msg], settings.max_history_messages)
            return PreparedTurn(
                conversation_id=conv.id, user_id=user_id, assistant_id=assistant.id,
                turns=turns, history_truncated=truncated,
                user_message=MessageOut.model_validate(user_msg),
            )
    except IntegrityError as exc:  # concurrent send raced us on seq / client id
        raise ApiError(409, "conflict", "Conversation changed concurrently; retry") from exc


def prepare_regenerate(
    settings: Settings, provider: LLMProvider, user_id: str, conversation_id: str
) -> PreparedTurn:
    try:
        with session_scope() as db:
            conv = _owned_conversation(db, user_id, conversation_id)
            active = _active_messages(db, conv.id)
            _ensure_idle(active)
            now = _now()
            while active and active[-1].role == "assistant":
                active[-1].superseded_at = now
                active.pop()
            if not active:
                raise ApiError(409, "nothing_to_regenerate", "There is no user message to answer")
            assistant = _placeholder(conv, _next_seq(db, conv.id), provider)
            db.add(assistant)
            conv.updated_at = now
            db.flush()
            turns, truncated = _history(active, settings.max_history_messages)
            return PreparedTurn(conv.id, user_id, assistant.id, turns, truncated)
    except IntegrityError as exc:
        raise ApiError(409, "conflict", "Conversation changed concurrently; retry") from exc


def edit_user_message(user_id: str, message_id: str, content: str, max_chars: int) -> str:
    """Edit a user message and supersede everything after it. Returns conversation id."""
    if len(content) > max_chars:
        raise ApiError(422, "message_too_long", f"Messages are limited to {max_chars} characters")
    if not content.strip():
        raise ApiError(422, "empty_message", "Message is empty")
    with session_scope() as db:
        msg = db.scalar(
            select(Message)
            .join(Conversation, Conversation.id == Message.conversation_id)
            .where(Message.id == message_id, Conversation.owner_id == user_id)
        )
        if msg is None or msg.superseded_at is not None:
            raise not_found("Message")
        if msg.role != "user":
            raise ApiError(422, "not_editable", "Only your own messages can be edited")
        active = _active_messages(db, msg.conversation_id)
        _ensure_idle(active)
        now = _now()
        # Supersede the original and everything after it, then append the edited copy.
        # Nothing is deleted, so the pre-edit history stays auditable.
        for m in active:
            if m.seq >= msg.seq:
                m.superseded_at = now
        db.add(
            Message(
                conversation_id=msg.conversation_id, seq=_next_seq(db, msg.conversation_id),
                role="user", content=content, status="complete", completed_at=now, edited_at=now,
            )
        )
        conv = db.get(Conversation, msg.conversation_id)
        conv.updated_at = now
        return msg.conversation_id


def fail_interrupted_streams() -> int:
    """At startup, mark replies left 'streaming' by a crashed process as errors."""
    with session_scope() as db:
        result = db.execute(
            update(Message)
            .where(Message.status == "streaming")
            .values(status="error", error_code="interrupted",
                    error_message="The server stopped before this reply finished.",
                    completed_at=_now())
        )
        return result.rowcount or 0


# --- streaming --------------------------------------------------------------------------
def _finalize(
    settings: Settings, prepared: PreparedTurn, provider: LLMProvider, content: str,
    status: str, completion: Completion | None = None, error: ProviderError | None = None,
) -> MessageOut:
    with session_scope() as db:
        msg = db.get(Message, prepared.assistant_id)
        msg.content = content
        msg.status = status
        msg.completed_at = _now()
        if completion is not None:
            msg.model = completion.model
            msg.stop_reason = completion.stop_reason
            msg.input_tokens = completion.input_tokens
            msg.output_tokens = completion.output_tokens
            in_price, out_price = settings.price_table.get(completion.model, (0.0, 0.0))
            db.add(
                UsageRecord(
                    user_id=prepared.user_id, message_id=msg.id, provider=provider.name,
                    model=completion.model, input_tokens=completion.input_tokens,
                    output_tokens=completion.output_tokens,
                    estimated_cost_usd=(completion.input_tokens * in_price
                                        + completion.output_tokens * out_price) / 1_000_000,
                )
            )
        if error is not None:
            msg.error_code = error.code
            msg.error_message = error.message[:500]
        db.flush()
        return MessageOut.model_validate(msg)


async def stream_reply(
    settings: Settings, provider: LLMProvider, prepared: PreparedTurn
) -> AsyncIterator[str]:
    cancel = cancel_registry.register(prepared.assistant_id)
    parts: list[str] = []
    finalized = False
    started = time.perf_counter()

    async def finish(status: str, **kw) -> MessageOut:
        nonlocal finalized
        finalized = True
        return await run_in_threadpool(
            _finalize, settings, prepared, provider, "".join(parts), status, **kw
        )

    try:
        if prepared.user_message is not None:
            yield sse("user_message", {"message": prepared.user_message.model_dump(mode="json")})
        yield sse("assistant_started", {
            "message_id": prepared.assistant_id,
            "provider": provider.name, "model": provider.model,
            "is_language_model": provider.is_language_model,
            "history_truncated": prepared.history_truncated,
        })

        completion: Completion | None = None
        async for item in provider.stream(settings.system_prompt, prepared.turns):
            if cancel.is_set():
                break
            if isinstance(item, TextDelta):
                parts.append(item.text)
                yield sse("delta", {"text": item.text})
            elif isinstance(item, Completion):
                completion = item

        if cancel.is_set():
            msg = await finish("cancelled")
            yield sse("done", {"message": msg.model_dump(mode="json")})
        elif completion is None:
            err = ProviderError("provider_incomplete", "The provider stream ended without completing.")
            msg = await finish("error", error=err)
            yield sse("error", {"code": err.code, "message": err.message, "message_id": msg.id})
        else:
            msg = await finish("complete", completion=completion)
            yield sse("done", {"message": msg.model_dump(mode="json"),
                               "served_by_fallback": completion.served_by_fallback})
        log_event(log, "reply_finished", status=msg.status, provider=provider.name,
                  message_id=msg.id, chars=len(msg.content),
                  duration_ms=round((time.perf_counter() - started) * 1000))
    except ProviderError as err:
        msg = await finish("error", error=err)
        log_event(log, "reply_failed", logging.WARNING, code=err.code, message_id=msg.id)
        yield sse("error", {"code": err.code, "message": err.message, "message_id": msg.id})
    except (asyncio.CancelledError, GeneratorExit):
        # Client disconnected (e.g. Stop button aborted the fetch). Persist the partial
        # text synchronously: awaiting inside a cancelled task is not reliable.
        if not finalized:
            finalized = True
            _finalize(settings, prepared, provider, "".join(parts), "cancelled")
            log_event(log, "reply_cancelled_by_disconnect", message_id=prepared.assistant_id)
        raise
    except Exception:
        log.exception("reply_crashed")
        err = ProviderError("internal_error", "An unexpected server error interrupted this reply.")
        if not finalized:
            msg = await finish("error", error=err)
            yield sse("error", {"code": err.code, "message": err.message, "message_id": msg.id})
    finally:
        cancel_registry.discard(prepared.assistant_id)
