
import uuid
from datetime import datetime

from sqlalchemy import String, DateTime, ForeignKey, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Document(Base):

    __tablename__ = "documents"

    # Unique document identifier
    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    # User who uploaded this document
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    # Original PDF filename
    filename: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    # Location where the PDF is stored
    file_path: Mapped[str] = mapped_column(
        String(500),
        nullable=False
    )

    # Document processing status
    status: Mapped[str] = mapped_column(
        String(50),
        default="uploaded",
        nullable=False
    )

    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Upload timestamp
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
