from sqlalchemy import Index, Computed

from sqlalchemy.dialects.postgresql import TSVECTOR

import uuid
from datetime import datetime

from sqlalchemy import (
    Text,
    Integer,
    DateTime,
    ForeignKey,
    Uuid,
    func
)

from sqlalchemy.orm import Mapped, mapped_column

from pgvector.sqlalchemy import Vector

from app.database import Base


class DocumentChunk(Base):

    __tablename__ = "document_chunks"

    __table_args__ = (
        Index(
            "ix_document_chunks_search_vector",
            "search_vector",
            postgresql_using="gin"
        ),
    )

    # Unique chunk identifier
    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    # Document to which this chunk belongs
    document_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    # Extracted text content
    content: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    # Original PDF page number
    page_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    # Section heading, if available
    section_heading: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    # Position of the chunk within the document
    chunk_index: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    # Embedding vector (FastEmbed model dimension: 384)
    embedding: Mapped[list[float] | None] = mapped_column(
        Vector(384),
        nullable=True
    )

    # PostgreSQL full-text search representation
    search_vector: Mapped[str] = mapped_column(
        TSVECTOR,
        Computed(
            "to_tsvector('english', content)",
            persisted=True
        )
    )

    # Record creation timestamp
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
