
from sqlalchemy.orm import Session

from app.retrieval.search import search_similar_chunks
from app.retrieval.sparse_search import search_keyword_chunks


RRF_K = 60


def reciprocal_rank_fusion(
    semantic_results: list[dict],
    keyword_results: list[dict],
    top_k: int = 5
) -> list[dict]:

    if top_k <= 0:
        raise ValueError("top_k must be greater than zero.")

    fused_results = {}

    # Process semantic rankings.
    for rank, result in enumerate(semantic_results, start=1):

        chunk_id = result["chunk_id"]

        if chunk_id not in fused_results:
            fused_results[chunk_id] = {
                **result,
                "rrf_score": 0.0,
                "semantic_rank": None,
                "keyword_rank": None
            }

        fused_results[chunk_id]["rrf_score"] += (
            1 / (RRF_K + rank)
        )

        fused_results[chunk_id]["semantic_rank"] = rank

    # Process keyword rankings.
    for rank, result in enumerate(keyword_results, start=1):

        chunk_id = result["chunk_id"]

        if chunk_id not in fused_results:
            fused_results[chunk_id] = {
                **result,
                "rrf_score": 0.0,
                "semantic_rank": None,
                "keyword_rank": None
            }

        fused_results[chunk_id]["rrf_score"] += (
            1 / (RRF_K + rank)
        )

        fused_results[chunk_id]["keyword_rank"] = rank

    # Sort by combined ranking score.
    results = sorted(
        fused_results.values(),
        key=lambda item: item["rrf_score"],
        reverse=True
    )

    return results[:top_k]


def hybrid_search(
    db: Session,
    question: str,
    document_id: str | None = None,
    top_k: int = 5
) -> list[dict]:

    if not question or not question.strip():
        raise ValueError("Search question cannot be empty.")

    if top_k <= 0:
        raise ValueError("top_k must be greater than zero.")

    semantic_results = search_similar_chunks(
        db=db,
        question=question,
        document_id=document_id,
        top_k=top_k
    )

    keyword_results = search_keyword_chunks(
        db=db,
        question=question,
        document_id=document_id,
        top_k=top_k
    )

    return reciprocal_rank_fusion(
        semantic_results=semantic_results,
        keyword_results=keyword_results,
        top_k=top_k
    )
