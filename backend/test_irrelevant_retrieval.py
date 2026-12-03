
import re

from time import perf_counter

from app.database import SessionLocal
from app.rag.pipeline import run_rag_pipeline
from app.retrieval.benchmark import BENCHMARK_DOCUMENT_ID
from app.generation.answer_generator import (
    INSUFFICIENT_CONTEXT_RESPONSE
)


QUESTION = "Who won the 2011 Cricket World Cup?"
TOP_K = 3


print("=" * 75)
print("IRRELEVANT RETRIEVAL HANDLING TEST")
print("=" * 75)


with SessionLocal() as db:

    start = perf_counter()

    result = run_rag_pipeline(
        db=db,
        question=QUESTION,
        document_id=BENCHMARK_DOCUMENT_ID,
        top_k=TOP_K
    )

    elapsed = perf_counter() - start


print("\nQUESTION:")
print(result["question"])

print("\nGENERATED RESPONSE:")
print(result["answer"])


print("\n" + "=" * 75)
print("RETRIEVED SOURCES")
print("=" * 75)


for source in result["sources"]:

    print("\nSource ID:", source["source_id"])
    print("Chunk index:", source["chunk_index"])
    print("Page number:", source["page_number"])
    print("Content preview:", source["content"][:300])


print("\nRETRIEVAL METADATA:")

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
print(f"Pipeline latency: {elapsed:.4f} seconds")


cited_ids = re.findall(
    r"\[(S[0-9]+)\]",
    result["answer"]
)


print("\nCITATION CHECK:")
print("Cited source IDs:", cited_ids)


print("\n" + "=" * 75)
print("VALIDATION")
print("=" * 75)


# Verify that retrieval actually returned evidence.
assert result["retrieval"]["retrieved_chunk_count"] == TOP_K
assert result["source_count"] == TOP_K

# Verify document isolation.
assert all(
    source["document_id"] == BENCHMARK_DOCUMENT_ID
    for source in result["sources"]
)

# Verify that the LLM was used.
assert result["provider"] == "groq"
assert result["finish_reason"] == "stop"
assert result["usage"]["total_tokens"] > 0

# Normalize whitespace before comparing responses.
actual_answer = " ".join(result["answer"].split())

expected_answer = " ".join(
    INSUFFICIENT_CONTEXT_RESPONSE.split()
)

assert actual_answer == expected_answer, (
    "The LLM did not return the expected "
    "insufficient context response."
)

assert cited_ids == [], (
    "An insufficient evidence response "
    "should not contain source citations."
)

print("Retrieved evidence exists: PASSED")
print("Document isolation: PASSED")
print("LLM generation: PASSED")
print("Insufficient evidence response: PASSED")
print("Citation absence: PASSED")


print("\nSTATUS CLASSIFICATION:")

assert result["status"] == "insufficient_context", (
    f"Expected insufficient_context, "
    f"but received {result['status']}."
)

print("Expected: insufficient_context")
print("Actual:", result["status"])
print("Status classification: PASSED")


print("\n" + "=" * 75)
print("All irrelevant retrieval assertions passed.")
print("=" * 75)
