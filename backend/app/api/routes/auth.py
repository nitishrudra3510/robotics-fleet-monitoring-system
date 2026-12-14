import time
from collections import defaultdict

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.auth.service import (
    authenticate_user,
    create_auth_session,
    delete_auth_session,
)
from app.database.dependencies import get_db
from app.schemas.auth import AuthStatusResponse, LoginRequest


router = APIRouter(prefix="/api/auth", tags=["auth"])
SESSION_COOKIE_NAME = "robotics_session"
DatabaseSession = Session
LOGIN_FAILURE_LIMIT = 5
LOGIN_FAILURE_WINDOW_SECONDS = 15 * 60
_login_failures: dict[tuple[str, str], list[float]] = defaultdict(list)


def _login_key(request: Request, username: str) -> tuple[str, str]:
    client = request.client.host if request.client is not None else "unknown"
    return client, username.strip().lower()


def _is_login_rate_limited(request: Request, username: str) -> bool:
    now = time.monotonic()
    stale_keys = [
        key
        for key, timestamps in _login_failures.items()
        if not timestamps or now - max(timestamps) >= LOGIN_FAILURE_WINDOW_SECONDS
    ]
    for key in stale_keys:
        _login_failures.pop(key, None)
    key = _login_key(request, username)
    failures = [
        timestamp
        for timestamp in _login_failures[key]
        if now - timestamp < LOGIN_FAILURE_WINDOW_SECONDS
    ]
    _login_failures[key] = failures
    return len(failures) >= LOGIN_FAILURE_LIMIT


def _record_login_failure(request: Request, username: str) -> None:
    key = _login_key(request, username)
    _login_failures[key].append(time.monotonic())


def _clear_login_failures(request: Request, username: str) -> None:
    _login_failures.pop(_login_key(request, username), None)


@router.get("/me", response_model=AuthStatusResponse)
def auth_status(request: Request, session: Session = Depends(get_db)) -> AuthStatusResponse:
    settings = request.app.state.auth_settings
    active = getattr(request.state, "auth_active", None)
    if not settings.enabled:
        return AuthStatusResponse(enabled=False, authenticated=False)
    if active is None:
        return AuthStatusResponse(enabled=True, authenticated=False)
    auth_record, user = active
    return AuthStatusResponse(
        enabled=True,
        authenticated=True,
        username=user.username,
        role=user.role,
        csrf_token=auth_record.csrf_token,
        expires_at=auth_record.expires_at.isoformat(),
    )


@router.post("/login", response_model=AuthStatusResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    session: Session = Depends(get_db),
) -> AuthStatusResponse:
    settings = request.app.state.auth_settings
    if not settings.enabled:
        return AuthStatusResponse(enabled=False, authenticated=False)
    if _is_login_rate_limited(request, payload.username):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Try again later.",
        )

    user = authenticate_user(session, payload.username, payload.password)
    if user is None:
        _record_login_failure(request, payload.username)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
        )
    record, csrf_token = create_auth_session(
        session,
        user,
        settings.session_ttl_minutes,
    )
    _clear_login_failures(request, payload.username)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=record.id,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        max_age=settings.session_ttl_minutes * 60,
        path="/",
    )
    return AuthStatusResponse(
        enabled=True,
        authenticated=True,
        username=user.username,
        role=user.role,
        csrf_token=csrf_token,
        expires_at=record.expires_at.isoformat(),
    )


@router.post("/logout", response_model=AuthStatusResponse)
def logout(
    request: Request,
    response: Response,
    session: Session = Depends(get_db),
) -> AuthStatusResponse:
    session_id = request.cookies.get(SESSION_COOKIE_NAME)
    if session_id:
        delete_auth_session(session, session_id)
    settings = request.app.state.auth_settings
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        path="/",
    )
    return AuthStatusResponse(
        enabled=settings.enabled,
        authenticated=False,
    )