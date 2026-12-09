from typing import Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, model_validator

from app.schemas.rag_metadata import (
    RAGMetadata,
    NonEmptyText,
    PositiveInteger,
)

from app.generation.constants import CANONICAL_ABSTENTION

from app.generation.verification_decision import (
    VERIFICATION_FAILURE_RESPONSE,
)

from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
)

from app.schemas.chat_session import (
    NonNegativeInteger,
    PaginationLimit,
)


# ==========================================================
# SHARED FIELD TYPES
# ==========================================================

QuestionText = Annotated[
    str,
    StringConstraints(
        strict=True,
        strip_whitespace=True,
        min_length=1,
        max_length=2000,
    ),
]

RetrievalTopK = Annotated[
    int,
    Field(
        strict=True,
        ge=1,
        le=5,
    ),
]


# ==========================================================
# MESSAGE REQUEST SCHEMA
# ==========================================================

class ChatMessageCreate(BaseModel):
    """Request body for asking a document-scoped question."""

    model_config = ConfigDict(
        extra="forbid",
        validate_default=True,
    )

    question: QuestionText

    top_k: RetrievalTopK = 3


# ==========================================================
# PAGINATION SCHEMA
# ==========================================================

class ChatPaginationParams(BaseModel):
    """Validated internal pagination parameters."""

    model_config = ConfigDict(
        extra="forbid",
        validate_default=True,
    )

    limit: PaginationLimit = 20

    offset: NonNegativeInteger = 0



# ==========================================================
# CHAT MESSAGE RESPONSE
# ==========================================================

class ChatMessageResponse(BaseModel):

    model_config = ConfigDict(
        from_attributes=True,
        extra="forbid",
    )

    id: UUID
    session_id: UUID
    sequence_number: PositiveInteger
    role: Literal["user", "assistant"]
    content: NonEmptyText
    rag_metadata: RAGMetadata | None
    created_at: AwareDatetime

    @model_validator(mode="after")
    def validate_role_metadata(self) -> Self:

        if self.role == "user":

            if self.rag_metadata is not None:
                raise ValueError(
                    "User messages cannot contain RAG metadata"
                )

        else:

            if self.rag_metadata is None:
                raise ValueError(
                    "Assistant messages require RAG metadata"
                )

            status = self.rag_metadata.status

            if status == "insufficient_context":

                if self.content != CANONICAL_ABSTENTION:
                    raise ValueError(
                        "Insufficient context requires canonical "
                        "abstention content"
                    )

            elif status in {
                "verification_rejected",
                "verification_failed",
            }:

                if self.content != VERIFICATION_FAILURE_RESPONSE:
                    raise ValueError(
                        "Verification rejection or failure requires "
                        "safe fallback content"
                    )

        return self



# ==========================================================
# MESSAGE PAIR RESPONSE
# ==========================================================

class ChatMessagePairResponse(BaseModel):

    model_config = ConfigDict(extra="forbid")

    user_message: ChatMessageResponse
    assistant_message: ChatMessageResponse

    @model_validator(mode="after")
    def validate_message_pair(self) -> Self:

        user = self.user_message
        assistant = self.assistant_message

        if user.role != "user":
            raise ValueError("Invalid user message role")

        if assistant.role != "assistant":
            raise ValueError("Invalid assistant message role")

        if user.id == assistant.id:
            raise ValueError("Duplicate message identifiers")

        if user.session_id != assistant.session_id:
            raise ValueError("Message session mismatch")

        if assistant.sequence_number != user.sequence_number + 1:
            raise ValueError("Non-consecutive message sequence")

        return self


# ==========================================================
# PAGINATED CONVERSATION HISTORY
# ==========================================================

class ChatMessageListResponse(BaseModel):

    model_config = ConfigDict(extra="forbid")

    items: list[ChatMessageResponse]
    total: NonNegativeInteger
    limit: PaginationLimit
    offset: NonNegativeInteger

    @model_validator(mode="after")
    def validate_message_history(self) -> Self:

        if len(self.items) > self.limit:
            raise ValueError("Message count exceeds pagination limit")

        if len(self.items) > max(self.total - self.offset, 0):
            raise ValueError("Inconsistent pagination totals")

        if self.items:

            session_id = self.items[0].session_id

            if any(
                item.session_id != session_id
                for item in self.items
            ):
                raise ValueError("Mixed conversation sessions")

        message_ids = [item.id for item in self.items]

        if len(message_ids) != len(set(message_ids)):
            raise ValueError("Duplicate messages")

        sequences = [
            item.sequence_number for item in self.items
        ]

        if any(
            current >= following
            for current, following in zip(
                sequences, sequences[1:]
            )
        ):
            raise ValueError("Invalid message sequence order")

        return self
