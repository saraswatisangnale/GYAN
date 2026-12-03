"""Integration tests: one user can never read or change another user's data."""

import uuid

import pytest
from fastapi.testclient import TestClient

from .conftest import make_client, new_conversation, register, send

pytestmark = pytest.mark.integration


@pytest.fixture
def two_users(app):
    with make_client(app) as alice, make_client(app) as mallory:
        register(alice, "alice@example.com")
        register(mallory, "mallory@example.com")
        conv = new_conversation(alice)
        r = send(alice, conv, "alice's private note")
        assert r.status_code == 200
        yield alice, mallory, conv


def _alice_message_ids(alice: TestClient, conv: str) -> list[str]:
    return [m["id"] for m in alice.get(f"/api/conversations/{conv}").json()["messages"]]


def test_cross_user_conversation_access_is_404(two_users):
    alice, mallory, conv = two_users
    assert mallory.get(f"/api/conversations/{conv}").status_code == 404
    assert mallory.patch(f"/api/conversations/{conv}", json={"title": "pwned"}).status_code == 404
    assert mallory.delete(f"/api/conversations/{conv}").status_code == 404
    r = send(mallory, conv, "inject")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
    assert mallory.post(f"/api/conversations/{conv}/regenerate").status_code == 404
    # Alice's data is untouched.
    detail = alice.get(f"/api/conversations/{conv}").json()
    assert detail["title"] != "pwned" and len(detail["messages"]) == 2


def test_cross_user_message_access_is_404(two_users):
    alice, mallory, conv = two_users
    user_msg, assistant_msg = _alice_message_ids(alice, conv)
    assert mallory.patch(f"/api/messages/{user_msg}", json={"content": "x"}).status_code == 404
    assert mallory.post(f"/api/messages/{assistant_msg}/cancel").status_code == 404


def test_cross_user_project_cannot_host_conversation(two_users):
    alice, mallory, _ = two_users
    alice_project = alice.get("/api/projects").json()[0]["id"]
    r = mallory.post("/api/conversations", json={"project_id": alice_project})
    assert r.status_code == 404


def test_lists_and_search_are_owner_scoped(two_users):
    alice, mallory, conv = two_users
    assert mallory.get("/api/conversations").json() == []
    assert mallory.get("/api/conversations/search", params={"q": "private"}).json() == []
    hits = alice.get("/api/conversations/search", params={"q": "private"}).json()
    assert [h["conversation_id"] for h in hits] == [conv]


def test_unknown_ids_are_404_not_500(two_users):
    alice, _, _ = two_users
    assert alice.get(f"/api/conversations/{uuid.uuid4()}").status_code == 404
