
from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.models.chat_session import ChatSession


# ==========================================================
# CREATE SESSION
# ==========================================================

def create_chat_session(
    db: Session,
    user_id: UUID,
    document_id: UUID,
    title: str = "New Chat",
) -> ChatSession:

    session = ChatSession(
        user_id=user_id,
        document_id=document_id,
        title=title,
    )

    db.add(session)
    db.flush()
    db.refresh(session)

    return session


# ==========================================================
# GET SESSION
# ==========================================================

def get_chat_session(
    db: Session,
    session_id: UUID,
    user_id: UUID,
) -> ChatSession | None:

    statement = select(ChatSession).where(
        ChatSession.id == session_id,
        ChatSession.user_id == user_id,
    )

    return db.execute(statement).scalar_one_or_none()


# ==========================================================
# LIST SESSIONS
# ==========================================================

def list_chat_sessions(
    db: Session,
    user_id: UUID,
    limit: int = 20,
    offset: int = 0,
) -> list[ChatSession]:

    statement = (
        select(ChatSession)
        .where(ChatSession.user_id == user_id)
        .order_by(
            ChatSession.updated_at.desc(),
            ChatSession.id.desc(),
        )
        .offset(offset)
        .limit(limit)
    )

    return list(db.execute(statement).scalars().all())


# ==========================================================
# COUNT SESSIONS
# ==========================================================

def count_chat_sessions(
    db: Session,
    user_id: UUID,
) -> int:

    statement = (
        select(func.count())
        .select_from(ChatSession)
        .where(ChatSession.user_id == user_id)
    )

    return db.execute(statement).scalar_one()


# ==========================================================
# LOCK SESSION
# ==========================================================

def lock_chat_session(
    db: Session,
    session_id: UUID,
    user_id: UUID,
) -> ChatSession | None:

    statement = (
        select(ChatSession)
        .where(
            ChatSession.id == session_id,
            ChatSession.user_id == user_id,
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    )

    return db.execute(statement).scalar_one_or_none()


# ==========================================================
# UPDATE SESSION TITLE
# ==========================================================

def update_chat_session_title(
    db: Session,
    session_id: UUID,
    user_id: UUID,
    title: str,
) -> ChatSession | None:

    session = lock_chat_session(
        db, session_id, user_id
    )

    if session is None:
        return None

    session.title = title
    session.updated_at = func.now()

    db.flush()
    db.refresh(session)

    return session


# ==========================================================
# DELETE SESSION
# ==========================================================

def delete_chat_session(
    db: Session,
    session_id: UUID,
    user_id: UUID,
) -> bool:

    session = lock_chat_session(
        db, session_id, user_id
    )

    if session is None:
        return False

    db.delete(session)
    db.flush()

    return True


# ==========================================================
# UPDATE LAST ACTIVITY
# ==========================================================

def touch_chat_session(
    db: Session,
    session_id: UUID,
    user_id: UUID,
) -> ChatSession | None:

    session = lock_chat_session(
        db, session_id, user_id
    )

    if session is None:
        return None

    session.updated_at = func.now()

    db.flush()
    db.refresh(session)

    return session
