
import uuid

from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    UniqueConstraint,
    Integer,
    Text,
    String,
    DateTime,
    ForeignKey,
    Uuid,
    func,
)

from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class ChatMessage(Base):

    __tablename__ = "chat_messages"

    __table_args__ = (
        CheckConstraint(
            "role IN ('user', 'assistant')",
            name="ck_chat_messages_valid_role",
        ),
        CheckConstraint(
            "sequence_number > 0",
            name="ck_chat_messages_positive_sequence",
        ),
        CheckConstraint(
            "length(btrim(content)) > 0",
            name="ck_chat_messages_content_nonempty",
        ),
        CheckConstraint(
            """
            (
                role = 'user'
                AND rag_metadata IS NULL
            )
            OR
            (
                role = 'assistant'
                AND rag_metadata IS NOT NULL
                AND jsonb_typeof(rag_metadata) = 'object'
            )
            """,
            name="ck_chat_messages_role_metadata",
        ),
        UniqueConstraint(
            "session_id",
            "sequence_number",
            name="uq_chat_messages_session_sequence",
        ),
    )

    # Unique message identifier
    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    # Conversation to which this message belongs
    session_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "chat_sessions.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    # Message ordering within a conversation
    sequence_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    # Message sender
    role: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    # Actual message content
    content: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    # Released RAG response metadata
    rag_metadata: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB(none_as_null=True),
        nullable=True,
    )

    # Message creation timestamp
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
