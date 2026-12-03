"""Pydantic request/response contracts. The frontend mirrors these in src/api/types.ts."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class _Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- auth -----------------------------------------------------------------------------
class Credentials(BaseModel):
    email: str = Field(max_length=320)
    password: str = Field(min_length=10, max_length=256)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        v = v.strip().lower()
        if not _EMAIL_RE.match(v):
            raise ValueError("invalid email address")
        return v


class LoginIn(BaseModel):
    email: str = Field(max_length=320)
    password: str = Field(max_length=256)


class DeleteAccountIn(BaseModel):
    password: str = Field(max_length=256)


class UserOut(_Out):
    id: str
    email: str
    created_at: datetime


# --- projects -------------------------------------------------------------------------
class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)


class ProjectOut(_Out):
    id: str
    name: str
    created_at: datetime


# --- conversations / messages ---------------------------------------------------------
class ConversationIn(BaseModel):
    project_id: str
    title: str | None = Field(default=None, max_length=200)


class ConversationPatch(BaseModel):
    title: str = Field(min_length=1, max_length=200)


class ConversationOut(_Out):
    id: str
    project_id: str
    title: str
    created_at: datetime
    updated_at: datetime


MessageStatus = Literal["complete", "streaming", "cancelled", "error"]


class MessageOut(_Out):
    id: str
    seq: int
    role: Literal["user", "assistant"]
    content: str
    status: MessageStatus
    provider: str | None = None
    model: str | None = None
    stop_reason: str | None = None
    error_code: str | None = None
    error_message: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    created_at: datetime
    completed_at: datetime | None = None
    edited_at: datetime | None = None


class ConversationDetail(ConversationOut):
    messages: list[MessageOut]


class SendMessageIn(BaseModel):
    content: str = Field(min_length=1)
    # Client-generated idempotency key: a retried POST cannot create a duplicate turn.
    client_message_id: str = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")


class EditMessageIn(BaseModel):
    content: str = Field(min_length=1)


class SearchHit(BaseModel):
    conversation_id: str
    conversation_title: str
    message_id: str | None
    snippet: str
    updated_at: datetime


class MetaOut(BaseModel):
    provider: str
    model: str
    is_language_model: bool
    provider_note: str
    max_message_chars: int
    phase: str
