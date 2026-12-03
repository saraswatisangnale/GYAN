"""Request dependencies: authentication and ownership-scoped lookups.

Every protected resource is fetched through a helper here that filters by the current
user's id. Routers never query conversations/messages by id alone.
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import Settings, get_settings
from .db import get_db
from .errors import ApiError, not_found
from .models import AuthSession, Conversation, Message, Project, User
from .security import hash_token


def _aware(dt: datetime) -> datetime:
    # SQLite returns naive datetimes; treat them as UTC.
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def current_user(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> User:
    token = request.cookies.get(settings.session_cookie_name)
    if not token:
        raise ApiError(401, "unauthenticated", "Sign in required")
    sess = db.scalar(select(AuthSession).where(AuthSession.token_hash == hash_token(token)))
    now = datetime.now(timezone.utc)
    if sess is None or sess.revoked_at is not None or _aware(sess.expires_at) <= now:
        raise ApiError(401, "unauthenticated", "Session expired or invalid")
    user = db.get(User, sess.user_id)
    if user is None:
        raise ApiError(401, "unauthenticated", "Session expired or invalid")
    request.state.session_id = sess.id
    return user


def owned_project(db: Session, user: User, project_id: str) -> Project:
    p = db.scalar(select(Project).where(Project.id == project_id, Project.owner_id == user.id))
    if p is None:
        raise not_found("Project")
    return p


def owned_conversation(db: Session, user: User, conversation_id: str) -> Conversation:
    c = db.scalar(
        select(Conversation).where(
            Conversation.id == conversation_id, Conversation.owner_id == user.id
        )
    )
    if c is None:
        raise not_found("Conversation")
    return c


def owned_message(db: Session, user: User, message_id: str) -> Message:
    m = db.scalar(
        select(Message)
        .join(Conversation, Conversation.id == Message.conversation_id)
        .where(Message.id == message_id, Conversation.owner_id == user.id)
    )
    if m is None:
        raise not_found("Message")
    return m
