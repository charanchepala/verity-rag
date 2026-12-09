
from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.models.chat_message import ChatMessage
from app.models.chat_session import ChatSession

from app.repositories.chat_session import lock_chat_session

from app.schemas.chat_message import ChatMessagePairResponse
from app.schemas.rag_metadata import RAGMetadata


# ==========================================================
# GET MESSAGE
# ==========================================================

def get_chat_message(
    db: Session,
    message_id: UUID,
    session_id: UUID,
    user_id: UUID,
) -> ChatMessage | None:

    statement = (
        select(ChatMessage)
        .join(
            ChatSession,
            ChatMessage.session_id == ChatSession.id,
        )
        .where(
            ChatMessage.id == message_id,
            ChatMessage.session_id == session_id,
            ChatSession.user_id == user_id,
        )
    )

    return db.execute(statement).scalar_one_or_none()


# ==========================================================
# LIST MESSAGES
# ==========================================================

def list_chat_messages(
    db: Session,
    session_id: UUID,
    user_id: UUID,
    limit: int = 20,
    offset: int = 0,
) -> list[ChatMessage]:

    statement = (
        select(ChatMessage)
        .join(
            ChatSession,
            ChatMessage.session_id == ChatSession.id,
        )
        .where(
            ChatMessage.session_id == session_id,
            ChatSession.user_id == user_id,
        )
        .order_by(ChatMessage.sequence_number.asc())
        .offset(offset)
        .limit(limit)
    )

    return list(db.execute(statement).scalars().all())


# ==========================================================
# COUNT MESSAGES
# ==========================================================

def count_chat_messages(
    db: Session,
    session_id: UUID,
    user_id: UUID,
) -> int:

    statement = (
        select(func.count())
        .select_from(ChatMessage)
        .join(
            ChatSession,
            ChatMessage.session_id == ChatSession.id,
        )
        .where(
            ChatMessage.session_id == session_id,
            ChatSession.user_id == user_id,
        )
    )

    return db.execute(statement).scalar_one()


# ==========================================================
# SEQUENCE NUMBER ALLOCATION
# ==========================================================

def get_next_sequence_number(
    db: Session,
    session_id: UUID,
    user_id: UUID,
) -> int | None:

    session = lock_chat_session(
        db, session_id, user_id
    )

    if session is None:
        return None

    statement = (
        select(
            func.coalesce(
                func.max(ChatMessage.sequence_number),
                0,
            )
        )
        .where(ChatMessage.session_id == session_id)
    )

    current_sequence = db.execute(statement).scalar_one()

    return current_sequence + 1


# ==========================================================
# CREATE MESSAGE PAIR
# ==========================================================

def create_chat_message_pair(
    db: Session,
    session_id: UUID,
    user_id: UUID,
    question: str,
    answer: str,
    rag_metadata: RAGMetadata,
) -> tuple[ChatMessage, ChatMessage] | None:

    session = lock_chat_session(
        db, session_id, user_id
    )

    if session is None:
        return None

    metadata = RAGMetadata.model_validate(
        rag_metadata.model_dump()
    )

    if metadata.retrieval.document_id != session.document_id:
        raise ValueError("RAG metadata document scope mismatch")

    sequence_number = get_next_sequence_number(
        db, session_id, user_id
    )

    if sequence_number is None:
        return None

    user_message = ChatMessage(
        session_id=session_id,
        sequence_number=sequence_number,
        role="user",
        content=question,
        rag_metadata=None,
    )

    assistant_message = ChatMessage(
        session_id=session_id,
        sequence_number=sequence_number + 1,
        role="assistant",
        content=answer,
        rag_metadata=metadata.model_dump(mode="json"),
    )

    with db.begin_nested():

        db.add_all([
            user_message,
            assistant_message,
        ])

        session.updated_at = func.clock_timestamp()

        db.flush()

        db.refresh(user_message)
        db.refresh(assistant_message)
        db.refresh(session)

        ChatMessagePairResponse.model_validate({
            "user_message": user_message,
            "assistant_message": assistant_message,
        })

    return user_message, assistant_message
