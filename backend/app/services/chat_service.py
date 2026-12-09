from app.repositories import chat_message as message_repo

from app.schemas.chat_message import (
    ChatMessageCreate,
    ChatMessageListResponse,
    ChatMessagePairResponse,
    ChatPaginationParams,
)

from app.schemas.chat_session import (
    ChatSessionCreate,
    ChatSessionUpdate,
    ChatSessionResponse,
    ChatSessionListResponse,
)

from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.rag.pipeline import run_rag_pipeline
from app.models.user import User
from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.models.chat_session import ChatSession

from app.repositories import chat_session as session_repo

from app.services.exceptions import (
    ChatPersistenceError,
    RAGExecutionError,
    UserNotFoundError,
    InactiveUserError,
    DocumentNotFoundError,
    DocumentNotReadyError,
    ChatSessionNotFoundError,
)
from app.services.rag_metadata_adapter import adapt_pipeline_response


# ==========================================================
# ACTIVE USER VALIDATION
# ==========================================================

def _require_active_user(
    db: Session,
    user_id: UUID,
) -> User:

    statement = select(User).where(
        User.id == user_id
    ).execution_options(populate_existing=True)

    user = db.execute(statement).scalar_one_or_none()

    if user is None:
        raise UserNotFoundError()

    if not user.is_active:
        raise InactiveUserError()

    return user


# ==========================================================
# DOCUMENT OWNERSHIP VALIDATION
# ==========================================================

def _require_owned_document(
    db: Session,
    document_id: UUID,
    user_id: UUID,
    *,
    lock: bool = False,
) -> Document:

    statement = select(Document).where(
        Document.id == document_id,
        Document.user_id == user_id,
        Document.deleted_at.is_(None),
    ).execution_options(populate_existing=True)
    if lock:
        statement = statement.with_for_update()

    document = db.execute(statement).scalar_one_or_none()

    if document is None:
        raise DocumentNotFoundError()

    return document


# ==========================================================
# DOCUMENT READINESS VALIDATION
# ==========================================================

def _require_ready_document(
    db: Session,
    document_id: UUID,
    user_id: UUID,
    *,
    lock: bool = False,
) -> Document:

    document = _require_owned_document(
        db, document_id, user_id, lock=lock
    )

    statement = select(DocumentChunk.id).where(
        DocumentChunk.document_id == document.id,
        DocumentChunk.embedding.is_not(None),
        func.length(
            func.regexp_replace(
                DocumentChunk.content,
                r"\s+",
                "",
                "g",
            )
        ) > 0,
    ).limit(1)

    usable_chunk_id = db.execute(
        statement
    ).scalar_one_or_none()

    if usable_chunk_id is None:
        raise DocumentNotReadyError()

    return document


# ==========================================================
# CHAT SESSION OWNERSHIP VALIDATION
# ==========================================================

def _require_owned_session(
    db: Session,
    session_id: UUID,
    user_id: UUID,
    *,
    lock: bool = False,
) -> ChatSession:

    if lock:
        session = session_repo.lock_chat_session(
            db, session_id, user_id
        )
    else:
        session = session_repo.get_chat_session(
            db, session_id, user_id
        )

    if session is None:
        raise ChatSessionNotFoundError()

    _require_owned_document(
        db, session.document_id, user_id
    )

    return session


# ==========================================================
# CREATE SESSION
# ==========================================================

def create_session(
    db: Session,
    user_id: UUID,
    payload: ChatSessionCreate,
) -> ChatSessionResponse:

    try:
        _require_active_user(db, user_id)

        _require_ready_document(
            db,
            payload.document_id,
            user_id,
            lock=True,
        )

        session = session_repo.create_chat_session(
            db=db,
            user_id=user_id,
            document_id=payload.document_id,
            title=payload.title,
        )

        response = ChatSessionResponse.model_validate(
            session
        )

        db.commit()

        return response

    except Exception:
        db.rollback()
        raise


# ==========================================================
# GET SESSION
# ==========================================================

def get_session(
    db: Session,
    user_id: UUID,
    session_id: UUID,
) -> ChatSessionResponse:

    try:
        _require_active_user(db, user_id)

        session = _require_owned_session(
            db,
            session_id,
            user_id,
        )

        return ChatSessionResponse.model_validate(
            session
        )

    finally:
        db.rollback()


# ==========================================================
# LIST SESSIONS
# ==========================================================

def list_sessions(
    db: Session,
    user_id: UUID,
    pagination: ChatPaginationParams,
) -> ChatSessionListResponse:

    try:
        _require_active_user(db, user_id)

        ownership_filters = (
            ChatSession.user_id == user_id,
            Document.user_id == user_id,
            Document.deleted_at.is_(None),
        )

        statement = (
            select(ChatSession)
            .join(
                Document,
                ChatSession.document_id == Document.id,
            )
            .where(*ownership_filters)
            .order_by(
                ChatSession.updated_at.desc(),
                ChatSession.id.desc(),
            )
            .offset(pagination.offset)
            .limit(pagination.limit)
        )

        sessions = db.execute(
            statement
        ).scalars().all()

        count_statement = (
            select(func.count())
            .select_from(ChatSession)
            .join(
                Document,
                ChatSession.document_id == Document.id,
            )
            .where(*ownership_filters)
        )

        total = db.execute(
            count_statement
        ).scalar_one()

        return ChatSessionListResponse(
            items=[
                ChatSessionResponse.model_validate(session)
                for session in sessions
            ],
            total=total,
            limit=pagination.limit,
            offset=pagination.offset,
        )

    finally:
        db.rollback()


# ==========================================================
# RENAME SESSION
# ==========================================================

def rename_session(
    db: Session,
    user_id: UUID,
    session_id: UUID,
    payload: ChatSessionUpdate,
) -> ChatSessionResponse:

    try:
        _require_active_user(db, user_id)

        _require_owned_session(
            db,
            session_id,
            user_id,
            lock=True,
        )

        session = session_repo.update_chat_session_title(
            db=db,
            session_id=session_id,
            user_id=user_id,
            title=payload.title,
        )

        if session is None:
            raise ChatSessionNotFoundError()

        response = ChatSessionResponse.model_validate(
            session
        )

        db.commit()

        return response

    except Exception:
        db.rollback()
        raise


# ==========================================================
# DELETE SESSION
# ==========================================================

def delete_session(
    db: Session,
    user_id: UUID,
    session_id: UUID,
) -> None:

    try:
        _require_active_user(db, user_id)

        _require_owned_session(
            db,
            session_id,
            user_id,
            lock=True,
        )

        deleted = session_repo.delete_chat_session(
            db=db,
            session_id=session_id,
            user_id=user_id,
        )

        if not deleted:
            raise ChatSessionNotFoundError()

        db.commit()

    except Exception:
        db.rollback()
        raise


# ==========================================================
# GET MESSAGE HISTORY
# ==========================================================

def get_message_history(
    db: Session,
    user_id: UUID,
    session_id: UUID,
    pagination: ChatPaginationParams,
) -> ChatMessageListResponse:

    try:
        _require_active_user(db, user_id)

        _require_owned_session(
            db,
            session_id,
            user_id,
        )

        messages = message_repo.list_chat_messages(
            db=db,
            session_id=session_id,
            user_id=user_id,
            limit=pagination.limit,
            offset=pagination.offset,
        )

        total = message_repo.count_chat_messages(
            db=db,
            session_id=session_id,
            user_id=user_id,
        )

        return ChatMessageListResponse(
            items=messages,
            total=total,
            limit=pagination.limit,
            offset=pagination.offset,
        )

    finally:
        db.rollback()


def ask_question(
    db: Session,
    user_id: UUID,
    session_id: UUID,
    payload: ChatMessageCreate,
) -> ChatMessagePairResponse:
    """Generate a verified response and commit both messages together."""
    try:
        _require_active_user(db, user_id)
        session = _require_owned_session(db, session_id, user_id)
        document_id = session.document_id
        _require_ready_document(db, document_id, user_id)
    finally:
        db.rollback()

    try:
        result = run_rag_pipeline(
            db=db,
            question=payload.question,
            document_id=str(document_id),
            top_k=payload.top_k,
            release_read_transaction=True,
        )
        answer, metadata = adapt_pipeline_response(
            result,
            document_id=document_id,
            question=payload.question,
            top_k=payload.top_k,
        )
    except Exception:
        raise RAGExecutionError() from None
    finally:
        db.rollback()

    try:
        _require_active_user(db, user_id)
        session = _require_owned_session(db, session_id, user_id, lock=True)
        if session.document_id != document_id:
            raise ChatSessionNotFoundError()

        pair = message_repo.create_chat_message_pair(
            db=db,
            session_id=session_id,
            user_id=user_id,
            question=payload.question,
            answer=answer,
            rag_metadata=metadata,
        )
        if pair is None:
            raise ChatSessionNotFoundError()

        response = ChatMessagePairResponse(
            user_message=pair[0],
            assistant_message=pair[1],
        )
        db.commit()
        return response
    except (SQLAlchemyError, ValueError):
        db.rollback()
        raise ChatPersistenceError() from None
    except Exception:
        db.rollback()
        raise
