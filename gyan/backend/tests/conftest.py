"""Shared fixtures.

* The schema is built by running the real Alembic migrations once into a template
  SQLite file; each test gets a fresh copy (so migrations are exercised on every run).
* The LLM provider is replaced by ``ScriptedProvider``: a test double that emits exactly
  the deltas / errors a test asks for. Production code never uses it.
"""

from __future__ import annotations

import asyncio
import json
import shutil
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.providers import ChatTurn, Completion, ProviderError, StreamItem, TextDelta, get_provider

BACKEND = Path(__file__).resolve().parents[1]


class ScriptedProvider:
    name = "scripted-test"
    model = "scripted-test-model"
    is_language_model = False
    note = "test double"

    def __init__(self) -> None:
        self.deltas: list[str] = ["Hello", " ", "world"]
        self.error: ProviderError | None = None
        self.error_after: int = 0
        self.gate: asyncio.Event | None = None  # if set, wait on it after the first delta
        self.calls: list[list[ChatTurn]] = []
        self.stop_reason = "end_turn"

    async def stream(self, system: str, turns: list[ChatTurn]) -> AsyncIterator[StreamItem]:
        self.calls.append(list(turns))
        for i, d in enumerate(self.deltas):
            if self.error is not None and i == self.error_after:
                raise self.error
            yield TextDelta(d)
            if self.gate is not None and i == 0:
                await self.gate.wait()
        if self.error is not None and self.error_after >= len(self.deltas):
            raise self.error
        yield Completion(model=self.model, stop_reason=self.stop_reason, input_tokens=11, output_tokens=7)


@pytest.fixture(scope="session")
def template_db(tmp_path_factory) -> Path:
    path = tmp_path_factory.mktemp("tmpl") / "template.db"
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    cfg.attributes["database_url"] = f"sqlite:///{path.as_posix()}"
    command.upgrade(cfg, "head")
    return path


@pytest.fixture
def settings(tmp_path, template_db) -> Settings:
    db = tmp_path / "test.db"
    shutil.copy(template_db, db)
    return Settings(env="test", database_url=f"sqlite:///{db.as_posix()}",
                    message_rate_per_minute=1000, login_rate_per_minute=1000, log_level="WARNING")


@pytest.fixture
def provider() -> ScriptedProvider:
    return ScriptedProvider()


@pytest.fixture
def app(settings, provider):
    application = create_app(settings)
    application.dependency_overrides[get_provider] = lambda: provider
    return application


def make_client(app) -> TestClient:
    c = TestClient(app, headers={"X-Aether-Client": "web"})
    return c


@pytest.fixture
def client(app):
    with make_client(app) as c:
        yield c


def register(c: TestClient, email: str = "ada@example.com", password: str = "correct horse battery") -> dict:
    r = c.post("/api/auth/register", json={"email": email, "password": password})
    assert r.status_code == 201, r.text
    return r.json()


def first_project(c: TestClient) -> str:
    r = c.get("/api/projects")
    assert r.status_code == 200
    return r.json()[0]["id"]


def new_conversation(c: TestClient) -> str:
    r = c.post("/api/conversations", json={"project_id": first_project(c)})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def parse_sse(text: str) -> list[tuple[str, dict]]:
    events = []
    for block in text.strip().split("\n\n"):
        name, data = None, None
        for line in block.splitlines():
            if line.startswith("event: "):
                name = line[7:]
            elif line.startswith("data: "):
                data = json.loads(line[6:])
        if name:
            events.append((name, data))
    return events


def send(c: TestClient, conv_id: str, content: str, cmid: str | None = None):
    import uuid

    return c.post(f"/api/conversations/{conv_id}/messages",
                  json={"content": content, "client_message_id": cmid or uuid.uuid4().hex})
