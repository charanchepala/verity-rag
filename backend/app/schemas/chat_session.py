
from typing import Annotated
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
)


# ==========================================================
# SHARED FIELD TYPES
# ==========================================================

SessionTitle = Annotated[
    str,
    StringConstraints(
        strict=True,
        strip_whitespace=True,
        min_length=1,
        max_length=255,
    ),
]

NonNegativeInteger = Annotated[
    int,
    Field(
        strict=True,
        ge=0,
    ),
]

PaginationLimit = Annotated[
    int,
    Field(
        strict=True,
        ge=1,
        le=100,
    ),
]


# ==========================================================
# REQUEST SCHEMAS
# ==========================================================

class ChatSessionCreate(BaseModel):
    """Request body for creating a chat session."""

    model_config = ConfigDict(
        extra="forbid",
        validate_default=True,
    )

    document_id: UUID

    title: SessionTitle = "New Chat"


class ChatSessionUpdate(BaseModel):
    """Request body for renaming a chat session."""

    model_config = ConfigDict(
        extra="forbid",
    )

    title: SessionTitle


# ==========================================================
# RESPONSE SCHEMAS
# ==========================================================

class ChatSessionResponse(BaseModel):
    """Public representation of a chat session."""

    model_config = ConfigDict(
        from_attributes=True,
        extra="forbid",
    )

    id: UUID

    user_id: UUID

    document_id: UUID

    title: SessionTitle

    created_at: AwareDatetime

    updated_at: AwareDatetime


class ChatSessionListResponse(BaseModel):
    """Paginated collection of chat sessions."""

    model_config = ConfigDict(
        extra="forbid",
    )

    items: list[ChatSessionResponse]

    total: NonNegativeInteger

    limit: PaginationLimit

    offset: NonNegativeInteger
