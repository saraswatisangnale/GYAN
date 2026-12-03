"""Conversations and messages, including the SSE streaming endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from ..config import Settings, get_settings
from ..db import get_db
from ..deps import current_user, owned_conversation, owned_message, owned_project
from ..errors import ApiError
from ..models import AuditEvent, Conversation, Message, User
from ..providers import LLMProvider, get_provider
from ..schemas import (
    ConversationDetail,
    ConversationIn,
    ConversationOut,
    ConversationPatch,
    EditMessageIn,
    MessageOut,
    SearchHit,
    SendMessageIn,
)
from ..services import chat

router = APIRouter(prefix="/api", tags=["conversations"])

SSE_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}


def _detail(db: Session, conv: Conversation) -> ConversationDetail:
    msgs = db.scalars(
        select(Message)
        .where(Message.conversation_id == conv.id, Message.superseded_at.is_(None))
        .order_by(Message.seq)
    )
    return ConversationDetail(
        **ConversationOut.model_validate(conv).model_dump(),
        messages=[MessageOut.model_validate(m) for m in msgs],
    )


def _rate_limit(request: Request, user: User) -> None:
    retry = request.app.state.message_limiter.hit(user.id)
    if retry is not None:
        raise ApiError(429, "rate_limited", "Too many messages; slow down",
                       {"Retry-After": str(int(retry) + 1)})


@router.get("/conversations", response_model=list[ConversationOut])
def list_conversations(
    project_id: str | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    q = select(Conversation).where(Conversation.owner_id == user.id)
    if project_id:
        q = q.where(Conversation.project_id == project_id)
    return list(db.scalars(q.order_by(Conversation.updated_at.desc()).limit(500)))


@router.post("/conversations", response_model=ConversationOut, status_code=201)
def create_conversation(
    body: ConversationIn, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    project = owned_project(db, user, body.project_id)
    conv = Conversation(project_id=project.id, owner_id=user.id,
                        title=(body.title or chat.DEFAULT_TITLE).strip() or chat.DEFAULT_TITLE)
    db.add(conv)
    db.commit()
    return conv


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _snippet(text: str, term: str, width: int = 140) -> str:
    i = text.lower().find(term.lower())
    if i < 0:
        return text[:width]
    start = max(0, i - width // 3)
    s = text[start:start + width].replace("\n", " ")
    return ("…" if start else "") + s + ("…" if start + width < len(text) else "")


@router.get("/conversations/search", response_model=list[SearchHit])
def search(
    q: str = Query(min_length=1, max_length=200),
    user: User = Depends(current_user), db: Session = Depends(get_db),
):
    pattern = f"%{_escape_like(q.strip())}%"
    hits: dict[str, SearchHit] = {}
    for conv in db.scalars(
        select(Conversation)
        .where(Conversation.owner_id == user.id, Conversation.title.ilike(pattern, escape="\\"))
        .order_by(Conversation.updated_at.desc()).limit(50)
    ):
        hits[conv.id] = SearchHit(conversation_id=conv.id, conversation_title=conv.title,
                                  message_id=None, snippet=conv.title, updated_at=conv.updated_at)
    rows = db.execute(
        select(Message, Conversation)
        .join(Conversation, Conversation.id == Message.conversation_id)
        .where(Conversation.owner_id == user.id, Message.superseded_at.is_(None),
               or_(Message.content.ilike(pattern, escape="\\")))
        .order_by(Conversation.updated_at.desc(), Message.seq).limit(200)
    )
    for msg, conv in rows:
        if conv.id not in hits or hits[conv.id].message_id is None:
            hits[conv.id] = SearchHit(conversation_id=conv.id, conversation_title=conv.title,
                                      message_id=msg.id, snippet=_snippet(msg.content, q.strip()),
                                      updated_at=conv.updated_at)
    return sorted(hits.values(), key=lambda h: h.updated_at, reverse=True)[:50]


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail)
def get_conversation(conversation_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _detail(db, owned_conversation(db, user, conversation_id))


@router.patch("/conversations/{conversation_id}", response_model=ConversationOut)
def rename_conversation(
    conversation_id: str, body: ConversationPatch,
    user: User = Depends(current_user), db: Session = Depends(get_db),
):
    conv = owned_conversation(db, user, conversation_id)
    conv.title = body.title.strip()
    db.commit()
    return conv


@router.delete("/conversations/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    conv = owned_conversation(db, user, conversation_id)
    if db.scalar(select(Message.id).where(Message.conversation_id == conv.id, Message.status == "streaming")):
        raise ApiError(409, "reply_in_progress", "Stop the current reply before deleting")
    db.add(AuditEvent(user_id=user.id, action="conversation.delete",
                      target_type="conversation", target_id=conv.id))
    db.delete(conv)
    db.commit()


@router.post("/conversations/{conversation_id}/messages")
async def send_message(
    conversation_id: str, body: SendMessageIn, request: Request,
    user: User = Depends(current_user),
    settings: Settings = Depends(get_settings), provider: LLMProvider = Depends(get_provider),
):
    _rate_limit(request, user)
    prepared = await run_in_threadpool(
        chat.prepare_send, settings, provider, user.id, conversation_id,
        body.content, body.client_message_id,
    )
    return StreamingResponse(chat.stream_reply(settings, provider, prepared),
                             media_type="text/event-stream", headers=SSE_HEADERS)


@router.post("/conversations/{conversation_id}/regenerate")
async def regenerate(
    conversation_id: str, request: Request,
    user: User = Depends(current_user),
    settings: Settings = Depends(get_settings), provider: LLMProvider = Depends(get_provider),
):
    _rate_limit(request, user)
    prepared = await run_in_threadpool(chat.prepare_regenerate, settings, provider, user.id, conversation_id)
    return StreamingResponse(chat.stream_reply(settings, provider, prepared),
                             media_type="text/event-stream", headers=SSE_HEADERS)


@router.patch("/messages/{message_id}", response_model=ConversationDetail)
def edit_message(
    message_id: str, body: EditMessageIn,
    user: User = Depends(current_user), db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    conv_id = chat.edit_user_message(user.id, message_id, body.content, settings.max_message_chars)
    db.expire_all()
    return _detail(db, owned_conversation(db, user, conv_id))


@router.post("/messages/{message_id}/cancel", status_code=202)
def cancel_message(message_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    msg = owned_message(db, user, message_id)
    if msg.status != "streaming" or not chat.cancel_registry.cancel(msg.id):
        raise ApiError(409, "not_streaming", "This reply is not being generated")
    return {"status": "cancelling"}
