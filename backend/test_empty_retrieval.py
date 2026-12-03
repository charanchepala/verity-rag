
from uuid import uuid4
from unittest.mock import patch
from time import perf_counter

from app.database import SessionLocal
from app.rag.pipeline import run_rag_pipeline
from app.generation.answer_generator import (
    INSUFFICIENT_CONTEXT_RESPONSE
)


QUESTION = "What is multifactor authentication?"

# Generate a document ID that does not exist.
DOCUMENT_ID = str(uuid4())

TOP_K = 3


print("=" * 75)
print("EMPTY RETRIEVAL HANDLING TEST")
print("=" * 75)


with SessionLocal() as db:

    # Ensure the LLM is never called when evidence is absent.
    with patch(
        "app.generation.answer_generator.generate_llm_response",
        side_effect=AssertionError(
            "LLM must not be called without source context."
        )
    ) as mocked_llm:

        start = perf_counter()

        result = run_rag_pipeline(
            db=db,
            question=QUESTION,
            document_id=DOCUMENT_ID,
            top_k=TOP_K
        )

        elapsed = perf_counter() - start

        print("\nQUESTION:")
        print(result["question"])

        print("\nDOCUMENT ID:")
        print(DOCUMENT_ID)

        print("\nGENERATED RESPONSE:")
        print(result["answer"])

        print("\nGENERATION METADATA:")
        print("Status:", result["status"])
        print("Provider:", result["provider"])
        print("Model:", result["model"])
        print("Finish reason:", result["finish_reason"])
        print("Source count:", result["source_count"])

        print("\nRETRIEVAL METADATA:")

        for key, value in result["retrieval"].items():
            print(f"{key}: {value}")

        print("\nTOKEN USAGE:")

        for key, value in result["usage"].items():
            print(f"{key}: {value}")

        print("\nLLM API CALLS:")
        print(mocked_llm.call_count)

        print("\nPERFORMANCE:")
        print(f"Pipeline latency: {elapsed:.4f} seconds")

        # Verify insufficient context handling.
        assert result["status"] == "insufficient_context"

        assert result["answer"] == (
            INSUFFICIENT_CONTEXT_RESPONSE
        )

        assert result["sources"] == []
        assert result["source_count"] == 0

        assert result["provider"] is None
        assert result["model"] is None
        assert result["finish_reason"] is None

        assert result["retrieval"]["retrieved_chunk_count"] == 0

        assert result["usage"]["prompt_tokens"] == 0
        assert result["usage"]["completion_tokens"] == 0
        assert result["usage"]["total_tokens"] == 0

        mocked_llm.assert_not_called()

        print("\n" + "=" * 75)
        print("All empty retrieval assertions passed.")
        print("=" * 75)
