from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response

from app.api.auth import CurrentUser, Database
from app.schemas.chat_message import (
    ChatMessageCreate, ChatMessageListResponse, ChatMessagePairResponse, ChatPaginationParams,
)
from app.schemas.chat_session import (
    ChatSessionCreate, ChatSessionListResponse, ChatSessionResponse, ChatSessionUpdate,
)
from app.services import chat_service

router = APIRouter(prefix="/chat/sessions", tags=["Chat"])
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


@router.post("", status_code=201, response_model=ChatSessionResponse)
def create_session(payload: ChatSessionCreate, db: Database, user_id: CurrentUser):
    return chat_service.create_session(db, user_id, payload)


@router.get("", response_model=ChatSessionListResponse)
def list_sessions(db: Database, user_id: CurrentUser, limit: Limit = 20, offset: Offset = 0):
    return chat_service.list_sessions(db, user_id, ChatPaginationParams(limit=limit, offset=offset))


@router.get("/{session_id}", response_model=ChatSessionResponse)
def get_session(session_id: UUID, db: Database, user_id: CurrentUser):
    return chat_service.get_session(db, user_id, session_id)


@router.patch("/{session_id}", response_model=ChatSessionResponse)
def rename_session(
    session_id: UUID, payload: ChatSessionUpdate, db: Database, user_id: CurrentUser,
):
    return chat_service.rename_session(db, user_id, session_id, payload)


@router.delete("/{session_id}", status_code=204)
def delete_session(session_id: UUID, db: Database, user_id: CurrentUser):
    chat_service.delete_session(db, user_id, session_id)
    return Response(status_code=204)


@router.get("/{session_id}/messages", response_model=ChatMessageListResponse)
def history(
    session_id: UUID, db: Database, user_id: CurrentUser, limit: Limit = 20, offset: Offset = 0,
):
    return chat_service.get_message_history(
        db, user_id, session_id, ChatPaginationParams(limit=limit, offset=offset),
    )


@router.post("/{session_id}/messages", status_code=201, response_model=ChatMessagePairResponse)
def ask_question(
    session_id: UUID, payload: ChatMessageCreate, db: Database, user_id: CurrentUser,
):
    return chat_service.ask_question(db, user_id, session_id, payload)
