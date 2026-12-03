"""Authentication: register, login, logout, current user, account deletion."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import Settings, get_settings
from ..db import get_db
from ..deps import current_user
from ..errors import ApiError
from ..models import AuditEvent, AuthSession, Project, User
from ..schemas import Credentials, DeleteAccountIn, LoginIn, UserOut
from ..security import DUMMY_HASH, hash_password, hash_token, new_session_token, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _start_session(db: Session, response: Response, user: User, settings: Settings) -> None:
    token = new_session_token()
    db.add(
        AuthSession(
            user_id=user.id,
            token_hash=hash_token(token),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=settings.session_ttl_hours),
        )
    )
    response.set_cookie(
        settings.session_cookie_name, token,
        max_age=settings.session_ttl_hours * 3600, httponly=True,
        secure=settings.cookie_secure, samesite="lax", path="/",
    )


@router.post("/register", response_model=UserOut, status_code=201)
def register(
    body: Credentials, request: Request, response: Response,
    db: Session = Depends(get_db), settings: Settings = Depends(get_settings),
):
    limiter = request.app.state.login_limiter
    if (retry := limiter.hit(f"register:{_client_ip(request)}")) is not None:
        raise ApiError(429, "rate_limited", "Too many attempts", {"Retry-After": str(int(retry) + 1)})
    user = User(email=body.email, password_hash=hash_password(body.password))
    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:
        raise ApiError(409, "email_taken", "An account with this email already exists") from exc
    db.add(Project(owner_id=user.id, name="My first project"))
    db.add(AuditEvent(user_id=user.id, action="user.register", target_type="user", target_id=user.id))
    _start_session(db, response, user, settings)
    db.commit()
    return user


@router.post("/login", response_model=UserOut)
def login(
    body: LoginIn, request: Request, response: Response,
    db: Session = Depends(get_db), settings: Settings = Depends(get_settings),
):
    email = body.email.strip().lower()
    limiter = request.app.state.login_limiter
    if (retry := limiter.hit(f"login:{_client_ip(request)}:{email}")) is not None:
        raise ApiError(429, "rate_limited", "Too many attempts", {"Retry-After": str(int(retry) + 1)})
    user = db.scalar(select(User).where(User.email == email))
    # Always run the KDF so response time does not reveal whether the email exists.
    ok = verify_password(body.password, user.password_hash if user else DUMMY_HASH)
    if user is None or not ok:
        db.add(AuditEvent(user_id=user.id if user else None, action="user.login_failed"))
        db.commit()
        raise ApiError(401, "invalid_credentials", "Email or password is incorrect")
    _start_session(db, response, user, settings)
    db.add(AuditEvent(user_id=user.id, action="user.login"))
    db.commit()
    return user


@router.post("/logout", status_code=204)
def logout(
    request: Request, response: Response,
    db: Session = Depends(get_db), settings: Settings = Depends(get_settings),
):
    token = request.cookies.get(settings.session_cookie_name)
    if token:
        sess = db.scalar(select(AuthSession).where(AuthSession.token_hash == hash_token(token)))
        if sess and sess.revoked_at is None:
            sess.revoked_at = datetime.now(timezone.utc)
            db.add(AuditEvent(user_id=sess.user_id, action="user.logout"))
            db.commit()
    response.delete_cookie(settings.session_cookie_name, path="/")
    response.status_code = 204
    return response


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user


@router.delete("/me", status_code=204)
def delete_account(
    body: DeleteAccountIn, response: Response,
    user: User = Depends(current_user), db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    if not verify_password(body.password, user.password_hash):
        raise ApiError(401, "invalid_credentials", "Password is incorrect")
    # Audit row keeps only the id (user_id becomes NULL via ON DELETE SET NULL).
    db.add(AuditEvent(user_id=None, action="user.delete", target_type="user", target_id=user.id))
    db.delete(user)  # cascades: sessions, projects → conversations → messages, usage
    db.commit()
    response.delete_cookie(settings.session_cookie_name, path="/")
    response.status_code = 204
    return response
