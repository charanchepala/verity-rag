"""Validate and adapt a released pipeline response for document chat."""

from collections.abc import Mapping
from uuid import UUID

from pydantic import ValidationError

from app.generation.citation_validator import extract_citations
from app.generation.constants import CANONICAL_ABSTENTION
from app.generation.verification_decision import VERIFICATION_FAILURE_RESPONSE
from app.schemas.rag_metadata import RAGMetadata
from app.services.exceptions import RAGExecutionError


def adapt_pipeline_response(
    result: Mapping[str, object],
    *,
    document_id: UUID,
    question: str,
    top_k: int,
) -> tuple[str, RAGMetadata]:
    """Return a validated answer and metadata or raise a safe service error."""
    if not isinstance(result, Mapping) or result.get("question") != question.strip():
        raise RAGExecutionError()

    answer = result.get("answer")
    if not isinstance(answer, str) or not answer.strip():
        raise RAGExecutionError()

    try:
        metadata = RAGMetadata.model_validate({
            field: result[field]
            for field in RAGMetadata.model_fields
            if field != "schema_version"
        })
    except (KeyError, ValidationError):
        raise RAGExecutionError() from None

    if (
        metadata.retrieval.document_id != document_id
        or metadata.retrieval.requested_top_k != top_k
    ):
        raise RAGExecutionError()

    if metadata.status == "verified":
        if set(extract_citations(answer)) != {
            source.source_id for source in metadata.sources
        }:
            raise RAGExecutionError()
    else:
        expected = (
            CANONICAL_ABSTENTION
            if metadata.status == "insufficient_context"
            else VERIFICATION_FAILURE_RESPONSE
        )
        if answer != expected:
            raise RAGExecutionError()

    return answer, metadata
