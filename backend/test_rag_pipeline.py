
import re
from time import perf_counter

from app.database import SessionLocal
from app.retrieval.benchmark import BENCHMARK_DOCUMENT_ID
from app.rag.pipeline import run_rag_pipeline


QUESTION = "What is multifactor authentication?"
TOP_K = 3


print("=" * 75)
print("END-TO-END RAG PIPELINE TEST")
print("=" * 75)


db = SessionLocal()

try:

    start_time = perf_counter()

    result = run_rag_pipeline(
        db=db,
        question=QUESTION,
        document_id=BENCHMARK_DOCUMENT_ID,
        top_k=TOP_K
    )

    elapsed_time = perf_counter() - start_time

    print("\nQUESTION:")
    print(result["question"])

    print("\nGENERATED ANSWER:")
    print(result["answer"])

    print("\n" + "=" * 75)
    print("RETRIEVED SOURCES")
    print("=" * 75)

    for source in result["sources"]:

        print(f"\nSource ID: {source['source_id']}")
        print(f"Document ID: {source['document_id']}")
        print(f"Chunk ID: {source['chunk_id']}")
        print(f"Chunk index: {source['chunk_index']}")
        print(f"Page number: {source['page_number']}")

        preview = source["content"][:250]

        print(f"Content preview: {preview}")

    print("\n" + "=" * 75)
    print("RETRIEVAL METADATA")
    print("=" * 75)

    for key, value in result["retrieval"].items():
        print(f"{key}: {value}")

    print("\nGENERATION METADATA:")

    print("Status:", result["status"])
    print("Provider:", result["provider"])
    print("Model:", result["model"])
    print("Finish reason:", result["finish_reason"])
    print("Source count:", result["source_count"])

    print("\nTOKEN USAGE:")

    for key, value in result["usage"].items():
        print(f"{key}: {value}")

    print("\nPERFORMANCE:")

    print(f"Total pipeline latency: {elapsed_time:.3f} seconds")

    # Extract standardized citations.
    cited_ids = set(
        re.findall(r"\[(S[0-9]+)\]", result["answer"])
    )

    available_ids = {
        source["source_id"]
        for source in result["sources"]
    }

    print("\nCITATION CHECK:")

    print("Cited source IDs:", sorted(cited_ids))
    print("Available source IDs:", sorted(available_ids))
    print("Invalid source IDs:", sorted(cited_ids - available_ids))

    # Integration assertions.
    assert result["answer"]
    assert result["status"] == "generated"
    assert result["finish_reason"] == "stop"
    assert result["provider"] == "groq"

    assert result["source_count"] == TOP_K

    assert (
        result["retrieval"]["retrieved_chunk_count"] == TOP_K
    )

    assert all(
        source["document_id"] == BENCHMARK_DOCUMENT_ID
        for source in result["sources"]
    )

    assert cited_ids, "Generated answer contains no citations."

    assert cited_ids.issubset(available_ids), (
        "Generated answer contains invalid source citations."
    )

    print("\n" + "=" * 75)
    print("All end-to-end RAG pipeline assertions passed.")
    print("=" * 75)

finally:
    db.close()
