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


K_VALUES = [1, 3, 5]

retrieval_methods = {
    "Semantic": search_similar_chunks,
    "Keyword": search_keyword_chunks,
    "Hybrid": hybrid_search,
}


db = SessionLocal()

try:

    for k in K_VALUES:

        print("\n" + "=" * 75)
        print(f"RETRIEVAL EVALUATION | K = {k}")
        print("=" * 75)

        for method_name, search_function in retrieval_methods.items():

            total_precision = 0.0
            total_recall = 0.0
            total_rr = 0.0

            for question, relevant_ids in RELEVANCE_DATASET.items():

                results = search_function(
                    db=db,
                    question=question,
                    document_id=BENCHMARK_DOCUMENT_ID,
                    top_k=k,
                )

                retrieved_ids = [
                    result["chunk_index"]
                    for result in results
                ]

                total_precision += precision_at_k(
                    retrieved_ids,
                    relevant_ids,
                    k,
                )

                total_recall += recall_at_k(
                    retrieved_ids,
                    relevant_ids,
                    k,
                )

                total_rr += reciprocal_rank(
                    retrieved_ids,
                    relevant_ids,
                )

            query_count = len(RELEVANCE_DATASET)

            print(f"\n{method_name}")
            print(
                f"Mean Precision@{k}: "
                f"{total_precision / query_count:.4f}"
            )
            print(
                f"Mean Recall@{k}:    "
                f"{total_recall / query_count:.4f}"
            )
            print(
                f"MRR@{k}:            "
                f"{total_rr / query_count:.4f}"
            )

finally:
    db.close()