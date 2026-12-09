import uuid
from datetime import datetime
from sqlalchemy.dialects.postgresql import JSONB

from sqlalchemy import (
    Integer,
    Float,
    DateTime,
    ForeignKey,
    Uuid,
    func
)

from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class EvaluationResult(Base):

    __tablename__ = "evaluation_results"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    message_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("chat_messages.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    faithfulness: Mapped[float | None] = mapped_column(
        Float,
        nullable=True
    )

    answer_relevancy: Mapped[float | None] = mapped_column(
        Float,
        nullable=True
    )

    context_precision: Mapped[float | None] = mapped_column(
        Float,
        nullable=True
    )

    context_recall: Mapped[float | None] = mapped_column(
        Float,
        nullable=True
    )

    latency_ms: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True
    )

    prompt_tokens: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True
    )

    completion_tokens: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True
    )

    estimated_cost: Mapped[float | None] = mapped_column(
        Float,
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )


class BenchmarkRun(Base):
    __tablename__ = "benchmark_runs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(), primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(), ForeignKey("documents.id", ondelete="CASCADE"), index=True,
    )
    report: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
