import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import AuthSettings
from app.models.auth import AuthSession, AuthUser


PBKDF2_ITERATIONS = 200_000


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("ascii"),
        PBKDF2_ITERATIONS,
    ).hex()
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt}${digest}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, iterations_text, salt, expected = encoded.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        iterations = int(iterations_text)
        if iterations < PBKDF2_ITERATIONS:
            return False
        actual = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt.encode("ascii"),
            iterations,
        ).hex()
        return secrets.compare_digest(actual, expected)
    except (ValueError, UnicodeEncodeError):
        return False


def initialize_auth_user(session: Session, settings: AuthSettings) -> None:
    if not settings.enabled or settings.username is None:
        return
    existing = session.scalar(
        select(AuthUser).where(AuthUser.username == settings.username)
    )
    encoded = settings.password_hash
    if encoded is None and settings.password is not None:
        if existing is not None and verify_password(settings.password, existing.password_hash):
            return
        encoded = hash_password(settings.password)
    if encoded is None:
        return
    now = datetime.now(timezone.utc)
    if existing is None:
        session.add(
            AuthUser(
                username=settings.username,
                password_hash=encoded,
                role="admin",
                created_at=now,
                updated_at=now,
            )
        )
        session.commit()
    elif existing.password_hash != encoded:
        existing.password_hash = encoded
        existing.updated_at = now
        session.commit()


def authenticate_user(
    session: Session,
    username: str,
    password: str,
) -> AuthUser | None:
    user = session.scalar(select(AuthUser).where(AuthUser.username == username))
    if user is None:
        return None
    if not verify_password(password, user.password_hash):
        return None
    return user


def create_auth_session(
    session: Session,
    user: AuthUser,
    ttl_minutes: int,
) -> tuple[AuthSession, str]:
    session_id = secrets.token_urlsafe(32)
    csrf_token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    record = AuthSession(
        id=session_id,
        user_id=user.id,
        csrf_token=csrf_token,
        created_at=now,
        expires_at=now + timedelta(minutes=ttl_minutes),
    )
    session.add(record)
    session.commit()
    return record, csrf_token


def get_active_session(
    session: Session,
    session_id: str,
) -> tuple[AuthSession, AuthUser] | None:
    record = session.get(AuthSession, session_id)
    if record is None:
        return None
    now = datetime.now(timezone.utc)
    expires_at = record.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= now:
        session.delete(record)
        session.commit()
        return None
    user = session.get(AuthUser, record.user_id)
    if user is None:
        session.delete(record)
        session.commit()
        return None
    return record, user


def delete_auth_session(session: Session, session_id: str) -> None:
    record = session.get(AuthSession, session_id)
    if record is not None:
        session.delete(record)
        session.commit()