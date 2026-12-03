
import uuid
from datetime import datetime

from sqlalchemy import (
    Text,
    String,
    DateTime,
    ForeignKey,
    Uuid,
    func
)

from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class ChatMessage(Base):

    __tablename__ = "chat_messages"

    # Unique message identifier
    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    # Conversation to which this message belongs
    session_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("chat_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    # Who sent the message?
    role: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    # Actual message content
    content: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    # Message creation timestamp
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
