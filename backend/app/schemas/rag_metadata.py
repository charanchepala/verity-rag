from typing import Annotated, Literal, Self
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)


# ==========================================================
# SHARED FIELD TYPES
# ==========================================================

SourceIdentifier = Annotated[
    str,
    StringConstraints(
        strict=True,
        pattern=r"^S[1-9][0-9]*$",
    ),
]

NonNegativeInteger = Annotated[
    int,
    Field(
        strict=True,
        ge=0,
    ),
]

PositiveInteger = Annotated[
    int,
    Field(
        strict=True,
        ge=1,
    ),
]

NonEmptyText = Annotated[
    str,
    StringConstraints(
        strict=True,
        strip_whitespace=True,
        min_length=1,
    ),
]


# ==========================================================
# SOURCE AND CITATION SCHEMA
# ==========================================================

class RAGSource(BaseModel):
    """Released evidence supporting a verified answer."""

    model_config = ConfigDict(
        extra="forbid",
    )

    source_id: SourceIdentifier

    document_id: UUID

    chunk_id: UUID

    chunk_index: NonNegativeInteger

    page_number: PositiveInteger

    page_end: PositiveInteger | None

    content: NonEmptyText

    @model_validator(mode="after")
    def validate_page_range(self) -> Self:

        if (
            self.page_end is not None
            and self.page_end < self.page_number
        ):

            raise ValueError(
                "page_end must be greater than or equal "
                "to page_number"
            )

        return self




# ==========================================================
# TOKEN USAGE SCHEMAS
# ==========================================================

class RAGTokenUsage(BaseModel):

    model_config = ConfigDict(extra="forbid")

    prompt_tokens: NonNegativeInteger | None
    completion_tokens: NonNegativeInteger | None
    total_tokens: NonNegativeInteger | None

    @model_validator(mode="after")
    def validate_token_arithmetic(self) -> Self:

        values = (
            self.prompt_tokens,
            self.completion_tokens,
            self.total_tokens,
        )

        if all(value is not None for value in values):

            if (
                self.prompt_tokens + self.completion_tokens
                != self.total_tokens
            ):
                raise ValueError("Inconsistent token totals")

        return self


class RAGTotalUsage(RAGTokenUsage):

    usage_complete: Annotated[bool, Field(strict=True)]

    @model_validator(mode="after")
    def validate_usage_completeness(self) -> Self:

        values = (
            self.prompt_tokens,
            self.completion_tokens,
            self.total_tokens,
        )

        if self.usage_complete:

            if any(value is None for value in values):
                raise ValueError(
                    "Complete usage requires all token counts"
                )

        elif any(value is not None for value in values):

            raise ValueError(
                "Incomplete total usage requires null counts"
            )

        return self


# ==========================================================
# LATENCY SCHEMA
# ==========================================================

LatencySeconds = Annotated[
    float,
    Field(
        strict=True,
        ge=0,
        allow_inf_nan=False,
    ),
]


class RAGLatency(BaseModel):

    model_config = ConfigDict(extra="forbid")

    retrieval_seconds: LatencySeconds
    generation_seconds: LatencySeconds
    verification_seconds: LatencySeconds
    total_seconds: LatencySeconds



# ==========================================================
# RETRIEVAL SCHEMA
# ==========================================================

class RAGRetrieval(BaseModel):

    model_config = ConfigDict(extra="forbid")

    method: Literal["hybrid"]

    requested_top_k: Annotated[
        int, Field(strict=True, ge=1, le=5)
    ]

    retrieved_chunk_count: NonNegativeInteger

    document_id: UUID

    @model_validator(mode="after")
    def validate_chunk_count(self) -> Self:

        if self.retrieved_chunk_count > self.requested_top_k:
            raise ValueError(
                "Retrieved chunk count exceeds requested top_k"
            )

        return self


# ==========================================================
# VERIFICATION FIELD TYPES
# ==========================================================

StrictBoolean = Annotated[
    bool, Field(strict=True)
]

GroundingCoverage = Annotated[
    float,
    Field(
        strict=True,
        ge=0,
        le=1,
        allow_inf_nan=False,
    ),
]

VerificationExecutionStatus = Literal[
    "completed",
    "failed",
]

VerificationDecision = Literal[
    "accepted",
    "rejected",
    "abstained",
]


# ==========================================================
# VERIFICATION SCHEMA
# ==========================================================

class RAGVerification(BaseModel):

    model_config = ConfigDict(extra="forbid")

    execution_status: VerificationExecutionStatus

    decision: VerificationDecision

    verification_passed: StrictBoolean

    answer_release_allowed: StrictBoolean

    is_abstention: StrictBoolean

    reasons: list[NonEmptyText]

    grounding_coverage: GroundingCoverage | None

    grounding_attempted: StrictBoolean

    grounding_completed: StrictBoolean

    blocked_claim_count: NonNegativeInteger

    claim_count: NonNegativeInteger | None

    status_counts: dict[
        NonEmptyText, NonNegativeInteger
    ] | None

    verification_method: NonEmptyText | None

    llm_request_count: NonNegativeInteger | None

    failure_code: NonEmptyText | None

    failure_stage: NonEmptyText | None

    latency_seconds: LatencySeconds

    @model_validator(mode="after")
    def validate_verification_state(self) -> Self:

        if self.grounding_completed and not self.grounding_attempted:
            raise ValueError(
                "Grounding cannot complete without being attempted"
            )

        if self.decision == "accepted":

            if not (
                self.execution_status == "completed"
                and self.verification_passed
                and self.answer_release_allowed
                and not self.is_abstention
                and self.grounding_completed
                and self.grounding_coverage == 1.0
                and self.blocked_claim_count == 0
            ):
                raise ValueError(
                    "Inconsistent accepted verification state"
                )

        elif (
            self.verification_passed
            or self.answer_release_allowed
        ):
            raise ValueError(
                "Non-accepted answers cannot authorize release"
            )

        if self.is_abstention != (self.decision == "abstained"):
            raise ValueError(
                "Inconsistent abstention state"
            )

        if self.execution_status == "failed":

            if (
                self.decision != "rejected"
                or self.failure_code is None
                or self.failure_stage is None
            ):
                raise ValueError(
                    "Inconsistent verification failure state"
                )

        elif (
            self.failure_code is not None
            or self.failure_stage is not None
        ):
            raise ValueError(
                "Completed verification cannot contain failure details"
            )

        return self


# ==========================================================
# STRUCTURED RAG METADATA
# ==========================================================

RAGStatus = Literal[
    "verified",
    "insufficient_context",
    "verification_rejected",
    "verification_failed",
]

GenerationStatus = Literal[
    "generated",
    "insufficient_context",
    "incomplete",
]


class RAGMetadata(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        validate_default=True,
    )

    schema_version: Literal[1] = 1

    status: RAGStatus
    generation_status: GenerationStatus

    sources: list[RAGSource]
    source_count: NonNegativeInteger

    provider: NonEmptyText | None
    model: NonEmptyText | None
    finish_reason: NonEmptyText | None

    usage: RAGTokenUsage | None
    total_usage: RAGTotalUsage

    retrieval: RAGRetrieval
    verification: RAGVerification
    latency: RAGLatency

    @model_validator(mode="after")
    def validate_metadata_consistency(self) -> Self:

        verification = self.verification

        # Validate source count.

        if self.source_count != len(self.sources):
            raise ValueError("Inconsistent source count")

        if self.source_count > self.retrieval.retrieved_chunk_count:
            raise ValueError(
                "Released sources exceed retrieved chunks"
            )

        # Validate source uniqueness.

        source_ids = [
            source.source_id for source in self.sources
        ]

        if len(source_ids) != len(set(source_ids)):
            raise ValueError("Duplicate source identifiers")

        chunk_ids = [
            source.chunk_id for source in self.sources
        ]

        if len(chunk_ids) != len(set(chunk_ids)):
            raise ValueError("Duplicate source chunks")

        # Enforce document scope.

        if any(
            source.document_id != self.retrieval.document_id
            for source in self.sources
        ):
            raise ValueError("Source document scope mismatch")

        # Validate pipeline status.

        if verification.execution_status == "failed":
            expected_status = "verification_failed"
        else:
            expected_status = {
                "accepted": "verified",
                "rejected": "verification_rejected",
                "abstained": "insufficient_context",
            }[verification.decision]

        if self.status != expected_status:
            raise ValueError("Inconsistent pipeline status")

        # Enforce controlled evidence release.

        if self.status == "verified":

            if (
                not self.sources
                or self.generation_status != "generated"
                or self.finish_reason != "stop"
            ):
                raise ValueError(
                    "Invalid verified response metadata"
                )

        elif self.sources:
            raise ValueError(
                "Unverified responses cannot release sources"
            )

        # Validate combined token usage.

        if self.total_usage.usage_complete:

            if self.usage is None:
                raise ValueError("Generation usage is missing")

            for field in (
                "prompt_tokens",
                "completion_tokens",
                "total_tokens",
            ):
                generation = getattr(self.usage, field)
                combined = getattr(self.total_usage, field)

                if generation is None or combined < generation:
                    raise ValueError(
                        "Inconsistent combined token usage"
                    )

        # Validate duplicated verification timing.

        if (
            self.verification.latency_seconds
            != self.latency.verification_seconds
        ):
            raise ValueError("Inconsistent verification latency")

        return self
