"""Health checks and non-secret runtime metadata."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text

from ..config import Settings, get_settings
from ..db import get_engine
from ..providers import LLMProvider, get_provider
from ..schemas import MetaOut

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/health/ready")
def ready():
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        return JSONResponse({"status": "unavailable", "database": "error"}, status_code=503)
    return {"status": "ok", "database": "ok"}


@router.get("/meta", response_model=MetaOut)
def meta(settings: Settings = Depends(get_settings), provider: LLMProvider = Depends(get_provider)):
    return MetaOut(
        provider=provider.name,
        model=provider.model,
        is_language_model=provider.is_language_model,
        provider_note=provider.note,
        max_message_chars=settings.max_message_chars,
        phase="1 — conversational core (no documents, tools or proof packets yet)",
    )
