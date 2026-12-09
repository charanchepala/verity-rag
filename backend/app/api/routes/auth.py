from typing import Annotated

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.auth import (
    CurrentUser, Database, SESSION_COOKIE, auth_key, issue_token, password_hash,
    unauthorized, verify_password, web_request,
)
from app.core.config import settings
from app.models.user import User

router = APIRouter(prefix="/auth", tags=["Authentication"])


def login_response(request: Request, response: Response, token: str) -> dict:
    if not web_request(request):
        return {"access_token": token, "token_type": "bearer"}
    response.set_cookie(
        SESSION_COOKIE, token, max_age=settings.AUTH_TOKEN_SECONDS, httponly=True,
        secure=settings.AUTH_COOKIE_SECURE, samesite="lax", path="/",
    )
    return {"authenticated": True}


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    email: Annotated[str, StringConstraints(strip_whitespace=True, max_length=255)]
    password: Annotated[str, StringConstraints(min_length=12, max_length=128)]

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        local, separator, domain = value.casefold().partition("@")
        if not separator or not local or "." not in domain or "@" in domain or any(
            char.isspace() or ord(char) < 32 for char in value
        ):
            raise ValueError("Enter a valid email address")
        return f"{local}@{domain}"


@router.post("/register", status_code=201)
def register(payload: Credentials, db: Database, request: Request, response: Response):
    auth_key()
    user = User(email=payload.email, hashed_password=password_hash(payload.password))
    db.add(user)
    try:
        db.flush()
        token = issue_token(user.id)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Account could not be created.") from None
    return login_response(request, response, token)


@router.post("/login")
def login(payload: Credentials, db: Database, request: Request, response: Response):
    auth_key()
    user = db.scalar(select(User).where(User.email == payload.email))
    valid = verify_password(payload.password, user.hashed_password if user else None)
    if not valid or user is None or not user.is_active:
        raise unauthorized()
    return login_response(request, response, issue_token(user.id))


@router.get("/me")
def account(db: Database, user_id: CurrentUser):
    user = db.get(User, user_id)
    return {"id": user.id, "email": user.email, "created_at": user.created_at}


@router.post("/logout", status_code=204)
def logout(request: Request):
    if not web_request(request):
        raise HTTPException(403, "Browser session header required.")
    response = Response(status_code=204)
    response.delete_cookie(
        SESSION_COOKIE, path="/", httponly=True, secure=settings.AUTH_COOKIE_SECURE,
        samesite="lax",
    )
    return response
