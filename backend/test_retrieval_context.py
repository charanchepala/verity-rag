from app.database import SessionLocal
from app.retrieval.hybrid_search import hybrid_search
from app.retrieval.benchmark import BENCHMARK_DOCUMENT_ID
from app.generation.context_builder import build_context
from app.ingestion.chunker import count_tokens


QUESTION = "What is multifactor authentication?"
TOP_K = 3

db = SessionLocal()

try:

    retrieved_chunks = hybrid_search(
        db=db,
        question=QUESTION,
        document_id=BENCHMARK_DOCUMENT_ID,
        top_k=TOP_K,
    )

    result = build_context(retrieved_chunks)

    print("=" * 75)
    print("QUESTION")
    print("=" * 75)
    print(QUESTION)

    print("\n" + "=" * 75)
    print("RETRIEVAL SUMMARY")
    print("=" * 75)

    print(f"Retrieved chunks: {len(retrieved_chunks)}")
    print(f"Usable sources: {result['source_count']}")

    print("\n" + "=" * 75)
    print("GENERATED CONTEXT")
    print("=" * 75)

    print(result["context"])

    print("\n" + "=" * 75)
    print("SOURCE MAPPING")
    print("=" * 75)

    for source in result["sources"]:

        print(f"\nSource ID: {source['source_id']}")
        print(f"Document ID: {source['document_id']}")
        print(f"Chunk ID: {source['chunk_id']}")
        print(f"Chunk index: {source['chunk_index']}")
        print(f"Page number: {source['page_number']}")
        print(f"Content tokens: {count_tokens(source['content'])}")

    print("\n" + "=" * 75)
    print("CONTEXT STATISTICS")
    print("=" * 75)

    print(f"Total characters: {len(result['context'])}")
    print(f"Estimated tokens: {count_tokens(result['context'])}")
    print(f"Total sources: {result['source_count']}")

    assert len(retrieved_chunks) == TOP_K
    assert result["source_count"] == TOP_K

    for source in result["sources"]:

        assert source["document_id"] == BENCHMARK_DOCUMENT_ID
        assert source["content"].strip()
        assert f"[Source: {source['source_id']}]" in result["context"]

    assert len({
        source["source_id"]
        for source in result["sources"]
    }) == result["source_count"]

    print("\nAll retrieval-context integration assertions passed.")

finally:
    db.close()