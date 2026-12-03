
from time import perf_counter

total_start = perf_counter()

timings = {}


def record_timing(name, start):
    duration = perf_counter() - start
    timings[name] = duration
    print(f"{name}: {duration:.4f} seconds", flush=True)


print("=" * 75)
print("DETAILED RETRIEVAL PERFORMANCE PROFILING")
print("=" * 75)


# Stage 1: FastEmbed library import.
start = perf_counter()

from fastembed import TextEmbedding

record_timing("FastEmbed library import", start)


# Stage 2: Database module import.
start = perf_counter()

from app.database import SessionLocal
from sqlalchemy import text

record_timing("Database module import", start)


# Stage 3: Embedding module import and model construction.
start = perf_counter()

from app.embeddings.embedder import generate_embedding

record_timing("Embedding module initialization", start)


# Stage 4: Retrieval module imports.
start = perf_counter()

from app.retrieval.search import search_similar_chunks
from app.retrieval.sparse_search import search_keyword_chunks
from app.retrieval.hybrid_search import hybrid_search
from app.retrieval.benchmark import BENCHMARK_DOCUMENT_ID

record_timing("Retrieval module imports", start)


QUESTION = "What is multifactor authentication?"
TOP_K = 3


# Stage 5: First embedding inference.
start = perf_counter()

first_embedding = generate_embedding(QUESTION)

record_timing("First embedding inference", start)


# Stage 6: Second embedding inference.
start = perf_counter()

second_embedding = generate_embedding(QUESTION)

record_timing("Second embedding inference", start)


assert len(first_embedding) == 384
assert len(second_embedding) == 384


db = SessionLocal()

try:

    # Stage 7: First database connection.
    start = perf_counter()

    db.execute(text("SELECT 1")).scalar()

    record_timing("First database connection", start)


    # Stage 8: Warm database query.
    start = perf_counter()

    db.execute(text("SELECT 1")).scalar()

    record_timing("Warm database query", start)


    # Stage 9: Semantic retrieval.
    start = perf_counter()

    semantic_results = search_similar_chunks(
        db=db,
        question=QUESTION,
        document_id=BENCHMARK_DOCUMENT_ID,
        top_k=TOP_K
    )

    record_timing("Semantic retrieval", start)


    # Stage 10: Keyword retrieval.
    start = perf_counter()

    keyword_results = search_keyword_chunks(
        db=db,
        question=QUESTION,
        document_id=BENCHMARK_DOCUMENT_ID,
        top_k=TOP_K
    )

    record_timing("Keyword retrieval", start)


    # Stage 11: Warm hybrid retrieval.
    start = perf_counter()

    hybrid_results = hybrid_search(
        db=db,
        question=QUESTION,
        document_id=BENCHMARK_DOCUMENT_ID,
        top_k=TOP_K
    )

    record_timing("Warm hybrid retrieval", start)


    print("\n" + "=" * 75)
    print("PERFORMANCE SUMMARY")
    print("=" * 75)

    for name, duration in timings.items():
        print(f"{name:35} {duration:10.4f} seconds")


    print("\nRETRIEVAL RESULTS:")

    print("Embedding dimensions:", len(first_embedding))
    print("Semantic results:", len(semantic_results))
    print("Keyword results:", len(keyword_results))
    print("Hybrid results:", len(hybrid_results))


    print("\nHYBRID RANKING:")

    for result in hybrid_results:
        print(
            f"Chunk: {result['chunk_index']} | "
            f"Page: {result['page_number']} | "
            f"RRF: {result['rrf_score']:.6f}"
        )


    slowest_stage = max(timings, key=timings.get)

    print("\nSLOWEST STAGE:")
    print(slowest_stage)
    print(f"Duration: {timings[slowest_stage]:.4f} seconds")


    print("\nTOTAL EXECUTION TIME:")
    print(f"{perf_counter() - total_start:.4f} seconds")


    print("\n" + "=" * 75)
    print("Detailed retrieval profiling completed.")
    print("=" * 75)

finally:
    db.close()
