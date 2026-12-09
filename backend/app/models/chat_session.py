
import uuid

from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    String,
    DateTime,
    ForeignKey,
    Uuid,
    func,
)

from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class ChatSession(Base):

    __tablename__ = "chat_sessions"

    __table_args__ = (
        CheckConstraint(
            "length(btrim(title)) > 0",
            name="ck_chat_sessions_title_nonempty",
        ),
    )

    # Unique session identifier
    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    # User who owns this conversation
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "users.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    # Document associated with this conversation
    document_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "documents.id",
            name="fk_chat_sessions_document_id",
            ondelete="RESTRICT",
        ),
        nullable=False,
        index=True,
    )

    # Conversation title
    title: Mapped[str] = mapped_column(
        String(255),
        default="New Chat",
        nullable=False,
    )

    # Session creation timestamp
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Last updated timestamp
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
