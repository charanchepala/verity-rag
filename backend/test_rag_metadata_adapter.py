from copy import deepcopy
from unittest.mock import MagicMock
from uuid import UUID, uuid4

import pytest

from app.rag.pipeline import run_rag_pipeline
from app.schemas.rag_metadata import RAGMetadata
from app.services.exceptions import RAGExecutionError
from app.services.rag_metadata_adapter import adapt_pipeline_response
from test_verified_rag_pipeline import (
    GENERATION_LLM_TARGET,
    GROUNDING_LLM_TARGET,
    QUESTION,
    RETRIEVAL_TARGET,
    RETRIEVED_CHUNKS,
    create_generation_response,
    create_llm_response,
)


@pytest.fixture
def run_pipeline(monkeypatch):
    document_id = uuid4()

    def run(status):
        db = MagicMock()
        chunks = deepcopy(RETRIEVED_CHUNKS)
        for chunk in chunks:
            chunk.update(document_id=str(document_id), chunk_id=str(uuid4()))
        chunks[0]["page_end"] = 2
        monkeypatch.setattr(
            RETRIEVAL_TARGET,
            MagicMock(return_value=[] if status == "insufficient_context" else chunks),
        )
        def generate(**kwargs):
            db.rollback.assert_called_once()
            return create_generation_response(
                finish_reason="length" if status == "verification_rejected" else "stop",
            )

        monkeypatch.setattr(GENERATION_LLM_TARGET, generate)
        monkeypatch.setattr(
            GROUNDING_LLM_TARGET,
            MagicMock(
                return_value=create_llm_response(None),
                side_effect=RuntimeError("private detail") if status == "verification_failed" else None,
            ),
        )
        result = run_rag_pipeline(
            db, QUESTION, str(document_id), release_read_transaction=True,
        )
        db.rollback.assert_called_once()
        return result

    return run


def adapt(result, **overrides):
    expected = {
        "document_id": UUID(result["retrieval"]["document_id"]),
        "question": QUESTION,
        "top_k": 3,
    }
    return adapt_pipeline_response(result, **(expected | overrides))


@pytest.mark.parametrize("status", [
    "verified", "insufficient_context", "verification_rejected", "verification_failed",
])
def test_pipeline_response_is_compatible(run_pipeline, status):
    result = run_pipeline(status)
    original = deepcopy(result)
    answer, metadata = adapt(result | {"draft_answer": "private detail"})

    assert result == original
    assert answer == result["answer"]
    assert metadata.status == status
    assert RAGMetadata.model_validate_json(metadata.model_dump_json()) == metadata
    assert "private detail" not in metadata.model_dump_json()
    if status == "verified":
        assert [source.source_id for source in metadata.sources] == ["S1"]
        assert metadata.sources[0].page_end == 2
    else:
        assert metadata.sources == []


@pytest.mark.parametrize("overrides", [
    {"document_id": UUID(int=0)}, {"question": "a different question"}, {"top_k": 5},
])
def test_pipeline_scope_must_match_request(run_pipeline, overrides):
    with pytest.raises(RAGExecutionError):
        adapt(run_pipeline("verified"), **overrides)


def test_inconsistent_answer_and_evidence_are_blocked(run_pipeline):
    verified = run_pipeline("verified")
    with pytest.raises(RAGExecutionError):
        adapt(verified | {"answer": "An answer without citations"})
    abstention = run_pipeline("insufficient_context")
    with pytest.raises(RAGExecutionError):
        adapt(abstention | {"answer": verified["answer"]})
