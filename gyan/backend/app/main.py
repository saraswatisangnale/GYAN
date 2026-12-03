"""Application factory.

Run locally:  uvicorn app.main:app --reload --port 8000 --no-access-log
(uvicorn's access log would record query strings, e.g. search terms; our own
RequestContextMiddleware logs method/path/status only.)
"""

from __future__ import annotations

import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from .config import Settings, get_settings
from .db import init_engine
from .errors import install_error_handlers
from .logging_setup import configure_logging, log_event, request_id_var
from .ratelimit import SlidingWindowLimiter
from .routers import auth, conversations, projects, system
from .services.chat import fail_interrupted_streams

log = logging.getLogger("aether.http")

UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


class RequestContextMiddleware:
    """Pure ASGI middleware (streaming-safe): request ids, CSRF header check,
    security headers and one structured access-log line per request.

    CSRF defence: browsers cannot attach a custom header cross-site without a CORS
    preflight, and our CORS policy only grants that to configured origins.
    """

    def __init__(self, app: ASGIApp, csrf_header: str):
        self.app = app
        self.csrf_header = csrf_header

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = Headers(scope=scope)
        rid = headers.get("x-request-id") or uuid.uuid4().hex
        token = request_id_var.set(rid)
        started = time.perf_counter()
        status = {"code": 500}
        try:
            if (
                scope["method"] in UNSAFE_METHODS
                and scope["path"].startswith("/api/")
                and headers.get(self.csrf_header) != "web"
            ):
                resp = JSONResponse(
                    {"error": {"code": "csrf_header_missing",
                               "message": f"Missing {self.csrf_header} header"}},
                    status_code=403,
                )
                status["code"] = 403
                await resp(scope, receive, send)
                return

            async def send_wrapper(message: Message) -> None:
                if message["type"] == "http.response.start":
                    status["code"] = message["status"]
                    extra = [
                        (b"x-request-id", rid.encode()),
                        (b"x-content-type-options", b"nosniff"),
                        (b"referrer-policy", b"no-referrer"),
                    ]
                    message = {**message, "headers": list(message.get("headers", [])) + extra}
                await send(message)

            await self.app(scope, receive, send_wrapper)
        finally:
            log_event(log, "request", method=scope["method"], path=scope["path"],
                      status=status["code"],
                      duration_ms=round((time.perf_counter() - started) * 1000))
            request_id_var.reset(token)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)
    init_engine(settings.database_url)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        # Schema is managed by Alembic (`alembic upgrade head`), never created implicitly.
        n = fail_interrupted_streams()
        if n:
            log_event(log, "recovered_interrupted_replies", count=n)
        yield

    app = FastAPI(title="GYAN API", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings
    # Make every Depends(get_settings) see the settings this app was built with.
    app.dependency_overrides[get_settings] = lambda: settings
    app.state.login_limiter = SlidingWindowLimiter(settings.login_rate_per_minute)
    app.state.message_limiter = SlidingWindowLimiter(settings.message_rate_per_minute)

    install_error_handlers(app)

    app.add_middleware(RequestContextMiddleware, csrf_header=settings.csrf_header)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Content-Type", settings.csrf_header, "X-Request-ID"],
    )

    for r in (system.router, auth.router, projects.router, conversations.router):
        app.include_router(r)
    return app


app = create_app()
