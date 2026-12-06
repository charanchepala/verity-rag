
from app.database import SessionLocal
from app.retrieval.search import search_similar_chunks

QUESTION = "What are text embeddings, how do embedding models convert text into vectors, and how are vectors used for semantic search?"

from app.retrieval.benchmark import (
    UPGRADED_BENCHMARK_DOCUMENT_ID,
)


DOCUMENT_ID = UPGRADED_BENCHMARK_DOCUMENT_ID


db = SessionLocal()

try:
    results = search_similar_chunks(
        db=db,
        question=QUESTION,
        document_id=DOCUMENT_ID,
        top_k=5
    )

    assert isinstance(results, list)

    assert 1 <= len(results) <= 5, (
        "Unexpected semantic retrieval result count."
    )

    seen_ids = set()
    seen_indices = set()

    for result in results:

        assert result["document_id"] == DOCUMENT_ID

        assert isinstance(result["chunk_id"], str)
        assert result["chunk_id"]

        assert result["chunk_id"] not in seen_ids
        seen_ids.add(result["chunk_id"])

        assert type(result["chunk_index"]) is int
        assert 0 <= result["chunk_index"] < 13

        assert result["chunk_index"] not in seen_indices
        seen_indices.add(result["chunk_index"])

        assert type(result["page_number"]) is int
        assert type(result["page_end"]) is int

        assert (
            1
            <= result["page_number"]
            <= result["page_end"]
            <= 6
        )

        assert isinstance(result["content"], str)
        assert result["content"].strip()

    print("\nSemantic Search Results")
    print("=" * 50)

    for result in results:
        print("\n------------------------------")
        print("Document ID:", result["document_id"])
        print("Chunk ID:", result["chunk_id"])
        print("Chunk:", result["chunk_index"])
        print("Pages:", result["page_number"], "-", result["page_end"])
        print("Similarity:", result["similarity"])
        print("Content:", result["content"])

    print("\nTotal results:", len(results))
    print("Retrieval integrity: PASSED")
    print("Overall result: PASSED")

finally:
    db.close()
