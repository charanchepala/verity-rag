
from time import perf_counter

total_start = perf_counter()

from app.database import SessionLocal
from app.retrieval.hybrid_search import hybrid_search
from app.retrieval.benchmark import BENCHMARK_DOCUMENT_ID
from app.generation.context_builder import build_context
from app.generation.prompt_builder import build_prompt
from app.generation.llm_client import generate_llm_response
from app.generation.citation_normalizer import normalize_citations

import_time = perf_counter() - total_start


QUESTION = "What is multifactor authentication?"
TOP_K = 3

timings = {}


print("=" * 75)
print("RAG PERFORMANCE PROFILING")
print("=" * 75)

print(f"\nModule import time: {import_time:.4f} seconds")


db = SessionLocal()

try:

    # Stage 1: Hybrid retrieval (cold run).
    start = perf_counter()

    retrieved_chunks = hybrid_search(
        db=db,
        question=QUESTION,
        document_id=BENCHMARK_DOCUMENT_ID,
        top_k=TOP_K
    )

    timings["Cold hybrid retrieval"] = perf_counter() - start

    # Stage 2: Hybrid retrieval (warm run).
    start = perf_counter()

    warm_chunks = hybrid_search(
        db=db,
        question=QUESTION,
        document_id=BENCHMARK_DOCUMENT_ID,
        top_k=TOP_K
    )

    timings["Warm hybrid retrieval"] = perf_counter() - start

    # Stage 3: Context construction.
    start = perf_counter()

    context_result = build_context(retrieved_chunks)

    timings["Context construction"] = perf_counter() - start

    # Stage 4: Prompt construction.
    start = perf_counter()

    prompt_result = build_prompt(
        question=QUESTION,
        context=context_result["context"]
    )

    timings["Prompt construction"] = perf_counter() - start

    # Stage 5: Groq API request.
    start = perf_counter()

    llm_result = generate_llm_response(
        system_prompt=prompt_result["system_prompt"],
        user_prompt=prompt_result["user_prompt"]
    )

    timings["Groq API request"] = perf_counter() - start

    # Stage 6: Citation normalization.
    start = perf_counter()

    answer = normalize_citations(llm_result["answer"])

    timings["Citation normalization"] = perf_counter() - start

    total_elapsed = perf_counter() - total_start

    print("\nQUESTION:")
    print(QUESTION)

    print("\nGENERATED ANSWER:")
    print(answer)

    print("\n" + "=" * 75)
    print("PERFORMANCE BREAKDOWN")
    print("=" * 75)

    print(f"{'Module imports':30} {import_time:10.4f} seconds")

    for stage, duration in timings.items():
        print(f"{stage:30} {duration:10.4f} seconds")

    print("-" * 75)

    print(f"{'Total script duration':30} {total_elapsed:10.4f} seconds")

    cold_pipeline = sum(
        duration
        for stage, duration in timings.items()
        if stage != "Warm hybrid retrieval"
    )

    warm_pipeline = sum(
        duration
        for stage, duration in timings.items()
        if stage != "Cold hybrid retrieval"
    )

    print("\nESTIMATED PIPELINE LATENCY:")

    print(f"Cold pipeline: {cold_pipeline:.4f} seconds")
    print(f"Warm pipeline: {warm_pipeline:.4f} seconds")

    slowest_stage = max(timings, key=timings.get)

    print("\nSLOWEST MEASURED STAGE:")
    print(slowest_stage)
    print(f"Duration: {timings[slowest_stage]:.4f} seconds")

    print("\nRETRIEVAL STATISTICS:")
    print("Cold retrieved chunks:", len(retrieved_chunks))
    print("Warm retrieved chunks:", len(warm_chunks))

    print("\nTOKEN USAGE:")

    for key, value in llm_result["usage"].items():
        print(f"{key}: {value}")

    print("\n" + "=" * 75)
    print("Performance profiling completed.")
    print("=" * 75)

finally:
    db.close()
