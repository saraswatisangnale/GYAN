"""Integration tests: authentication, sessions, CSRF header, account deletion."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.db import session_scope
from app.models import AuditEvent, AuthSession, Conversation, Message, User
from app.security import hash_password, verify_password

from .conftest import new_conversation, register, send

pytestmark = pytest.mark.integration


def test_password_hash_roundtrip_and_rejects_wrong():
    h = hash_password("s3cret-password!")
    assert h.startswith("scrypt$") and "s3cret" not in h
    assert verify_password("s3cret-password!", h)
    assert not verify_password("wrong-password", h)
    assert not verify_password("x", "garbage")


def test_register_sets_httponly_cookie_and_me_works(client):
    user = register(client)
    cookie = client.cookies.get("aether_session")
    assert cookie
    r = client.get("/api/auth/me")
    assert r.status_code == 200 and r.json()["email"] == user["email"]


def test_cookie_flags(app):
    with TestClient(app, headers={"X-Aether-Client": "web"}) as c:
        r = c.post("/api/auth/register", json={"email": "f@example.com", "password": "long enough pw"})
        header = r.headers["set-cookie"].lower()
        assert "httponly" in header and "samesite=lax" in header


def test_session_token_stored_hashed(client):
    register(client)
    token = client.cookies.get("aether_session")
    with session_scope() as db:
        hashes = list(db.scalars(select(AuthSession.token_hash)))
    assert token not in hashes and len(hashes[0]) == 64


def test_duplicate_email_rejected(client):
    register(client)
    r = client.post("/api/auth/register", json={"email": "ADA@example.com", "password": "another password"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "email_taken"


@pytest.mark.parametrize("body", [
    {"email": "not-an-email", "password": "long enough pw"},
    {"email": "a@b.co", "password": "short"},
])
def test_register_validation(client, body):
    r = client.post("/api/auth/register", json=body)
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"


def test_login_wrong_password_generic_error_and_audit(client):
    register(client)
    client.post("/api/auth/logout")
    r = client.post("/api/auth/login", json={"email": "ada@example.com", "password": "wrong password!"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "invalid_credentials"
    r2 = client.post("/api/auth/login", json={"email": "nobody@example.com", "password": "wrong password!"})
    assert r2.json()["error"] == r.json()["error"]  # no user enumeration via message
    with session_scope() as db:
        assert db.scalar(select(func.count()).where(AuditEvent.action == "user.login_failed")) == 2


def test_logout_revokes_session_server_side(client):
    register(client)
    token = client.cookies.get("aether_session")
    assert client.post("/api/auth/logout").status_code == 204
    client.cookies.set("aether_session", token)  # replay the old cookie
    assert client.get("/api/auth/me").status_code == 401


def test_unauthenticated_requests_rejected(client):
    for method, path in [("get", "/api/projects"), ("get", "/api/conversations"),
                         ("get", "/api/conversations/x"), ("post", "/api/conversations/x/regenerate")]:
        r = getattr(client, method)(path)
        assert r.status_code == 401, path


def test_csrf_header_required_on_unsafe_methods(app):
    with TestClient(app) as c:  # no X-Aether-Client header
        r = c.post("/api/auth/register", json={"email": "c@example.com", "password": "long enough pw"})
        assert r.status_code == 403 and r.json()["error"]["code"] == "csrf_header_missing"
        assert c.get("/api/health").status_code == 200  # safe methods unaffected


def test_login_rate_limited(app, settings):
    app.state.login_limiter.limit = 3
    with TestClient(app, headers={"X-Aether-Client": "web"}) as c:
        codes = [c.post("/api/auth/login", json={"email": "z@example.com", "password": "nope nope"}).status_code
                 for _ in range(4)]
    assert codes == [401, 401, 401, 429]


def test_delete_account_removes_all_data(client):
    register(client)
    conv = new_conversation(client)
    send(client, conv, "hello")
    bad = client.request("DELETE", "/api/auth/me", json={"password": "wrong password"})
    assert bad.status_code == 401
    r = client.request("DELETE", "/api/auth/me", json={"password": "correct horse battery"})
    assert r.status_code == 204
    with session_scope() as db:
        assert db.scalar(select(func.count()).select_from(User)) == 0
        assert db.scalar(select(func.count()).select_from(Conversation)) == 0
        assert db.scalar(select(func.count()).select_from(Message)) == 0
        assert db.scalar(select(func.count()).select_from(AuthSession)) == 0
        ev = db.scalar(select(AuditEvent).where(AuditEvent.action == "user.delete"))
        assert ev.user_id is None and ev.details is None  # id only, no content
    assert client.get("/api/auth/me").status_code == 401
