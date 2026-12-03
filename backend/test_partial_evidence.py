
import re

from time import perf_counter

from app.database import SessionLocal
from app.rag.pipeline import run_rag_pipeline
from app.retrieval.benchmark import BENCHMARK_DOCUMENT_ID
from app.generation.answer_generator import (
    INSUFFICIENT_CONTEXT_RESPONSE
)


QUESTION = (
    "What is multifactor authentication, "
    "and what was India's population in 2020?"
)

TOP_K = 3


print("=" * 75)
print("PARTIAL EVIDENCE HANDLING TEST")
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


cited_ids = set(
    re.findall(
        r"\[(S[0-9]+)\]",
        result["answer"]
    )
)

available_ids = {
    source["source_id"]
    for source in result["sources"]
}

invalid_ids = cited_ids - available_ids


print("\nCITATION CHECK:")
print("Cited source IDs:", sorted(cited_ids))
print("Available source IDs:", sorted(available_ids))
print("Invalid source IDs:", sorted(invalid_ids))


print("\n" + "=" * 75)
print("AUTOMATED VALIDATION")
print("=" * 75)


assert result["status"] == "generated"

assert result["provider"] == "groq"
assert result["finish_reason"] == "stop"

assert result["source_count"] == TOP_K
assert result["retrieval"]["retrieved_chunk_count"] == TOP_K

assert all(
    source["document_id"] == BENCHMARK_DOCUMENT_ID
    for source in result["sources"]
)

assert result["usage"]["total_tokens"] > 0

assert cited_ids, (
    "The supported answer must contain citations."
)

assert not invalid_ids, (
    f"Invalid citations detected: {invalid_ids}"
)

assert (
    " ".join(result["answer"].split())
    != " ".join(INSUFFICIENT_CONTEXT_RESPONSE.split())
), "The assistant refused the entire question."


print("Generation status: PASSED")
print("Document isolation: PASSED")
print("Retrieved source count: PASSED")
print("Citation presence: PASSED")
print("Citation ID validity: PASSED")
print("Complete refusal avoidance: PASSED")


print("\n" + "=" * 75)
print("MANUAL ANSWER VERIFICATION")
print("=" * 75)

print("1. Does the answer correctly explain MFA?")
print("2. Do the cited sources support the MFA explanation?")
print("3. Does the answer acknowledge missing population data?")
print("4. Does the answer avoid inventing population statistics?")


print("\n" + "=" * 75)
print("All automated partial evidence assertions passed.")
print("Manual factual verification is still required.")
print("=" * 75)
