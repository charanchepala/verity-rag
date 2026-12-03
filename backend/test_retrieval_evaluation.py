from app.database import SessionLocal
from app.retrieval.benchmark import (
    BENCHMARK_DOCUMENT_ID,
    RELEVANCE_DATASET,
)
from app.retrieval.search import search_similar_chunks
from app.retrieval.sparse_search import search_keyword_chunks
from app.retrieval.hybrid_search import hybrid_search
from app.retrieval.evaluator import (
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
)


TOP_K = 3

retrieval_methods = {
    "Semantic": search_similar_chunks,
    "Keyword": search_keyword_chunks,
    "Hybrid": hybrid_search,
}

totals = {
    method: {
        "precision": 0.0,
        "recall": 0.0,
        "mrr": 0.0,
    }
    for method in retrieval_methods
}


db = SessionLocal()

try:
    for question, relevant_ids in RELEVANCE_DATASET.items():

        print("\n" + "=" * 70)
        print(f"QUERY: {question}")
        print("=" * 70)

        for method_name, search_function in retrieval_methods.items():

            results = search_function(
                db=db,
                question=question,
                document_id=BENCHMARK_DOCUMENT_ID,
                top_k=TOP_K,
            )

            retrieved_ids = [
                result["chunk_index"]
                for result in results
            ]

            precision = precision_at_k(
                retrieved_ids,
                relevant_ids,
                TOP_K,
            )

            recall = recall_at_k(
                retrieved_ids,
                relevant_ids,
                TOP_K,
            )

            rr = reciprocal_rank(
                retrieved_ids,
                relevant_ids,
            )

            totals[method_name]["precision"] += precision
            totals[method_name]["recall"] += recall
            totals[method_name]["mrr"] += rr

            print(f"\n{method_name}")
            print(f"Retrieved chunks: {retrieved_ids}")
            print(f"Precision@{TOP_K}: {precision:.4f}")
            print(f"Recall@{TOP_K}:    {recall:.4f}")
            print(f"Reciprocal Rank:   {rr:.4f}")

    query_count = len(RELEVANCE_DATASET)

    print("\n" + "=" * 70)
    print("FINAL AVERAGE METRICS")
    print("=" * 70)

    for method_name, scores in totals.items():

        print(f"\n{method_name}")
        print(
            f"Mean Precision@{TOP_K}: "
            f"{scores['precision'] / query_count:.4f}"
        )
        print(
            f"Mean Recall@{TOP_K}:    "
            f"{scores['recall'] / query_count:.4f}"
        )
        print(
            f"Mean Reciprocal Rank:   "
            f"{scores['mrr'] / query_count:.4f}"
        )

finally:
    db.close()