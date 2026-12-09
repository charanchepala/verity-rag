"""Password authentication and short-lived signed bearer credentials."""

import hashlib
import hmac
import secrets
import time
from threading import BoundedSemaphore
from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database import get_db
from app.models.user import User

Database = Annotated[Session, Depends(get_db)]
bearer = HTTPBearer(auto_error=False)
password_slots = BoundedSemaphore(2)
SESSION_COOKIE = "verity_session"


def web_request(request: Request) -> bool:
    return request.headers.get("X-Verity-Client") == "web"


def password_hash(password: str, salt: bytes | None = None) -> str:
    salt = secrets.token_bytes(16) if salt is None else salt
    if not password_slots.acquire(blocking=False):
        raise HTTPException(429, "Too many authentication requests. Try again shortly.")
    try:
        key = hashlib.scrypt(
            password.encode(), salt=salt, n=2**17, r=8, p=1, maxmem=256 * 1024**2,
        )
    finally:
        password_slots.release()
    return f"scrypt${salt.hex()}${key.hex()}"


def verify_password(password: str, stored: str | None) -> bool:
    parts = (stored or "").split("$")
    if len(parts) == 3 and parts[0] == "scrypt":
        try:
            salt = bytes.fromhex(parts[1])
            if len(salt) == 16:
                return hmac.compare_digest(password_hash(password, salt), stored)
        except ValueError:
            pass
    password_hash(password, bytes(16))
    return False


def auth_key() -> bytes:
    value = settings.AUTH_SECRET
    if value is None or len(value.get_secret_value().encode()) < 32:
        raise HTTPException(503, "Authentication is unavailable.")
    return value.get_secret_value().encode()


def issue_token(user_id: UUID) -> str:
    payload = f"v1.{user_id.hex}.{int(time.time()) + settings.AUTH_TOKEN_SECONDS}"
    signature = hmac.new(auth_key(), payload.encode(), "sha256").hexdigest()
    return f"{payload}.{signature}"


def unauthorized() -> HTTPException:
    return HTTPException(
        401, "Authentication required.", headers={"WWW-Authenticate": "Bearer"},
    )


def current_user_id(
    db: Database,
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> UUID:
    if credentials is None and request.method not in {"GET", "HEAD", "OPTIONS"} and not web_request(request):
        raise unauthorized()
    token = credentials.credentials if credentials else request.cookies.get(SESSION_COOKIE, "")
    if not token or len(token) > 128:
        raise unauthorized()
    try:
        version, subject, expiry, signature = token.split(".")
        payload = f"{version}.{subject}.{expiry}"
        expected = hmac.new(auth_key(), payload.encode(), "sha256").hexdigest()
        if (
            not hmac.compare_digest(signature, expected)
            or version != "v1"
            or int(expiry) <= time.time()
        ):
            raise unauthorized()
        user_id = UUID(hex=subject)
    except (ValueError, TypeError):
        raise unauthorized() from None

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise unauthorized()
    return user_id


CurrentUser = Annotated[UUID, Depends(current_user_id)]
