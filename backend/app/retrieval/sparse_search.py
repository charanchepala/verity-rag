from app.retrieval.query_normalizer import normalize_query

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import DocumentChunk


def search_keyword_chunks(
    db: Session,
    question: str,
    document_id: str | None = None,
    top_k: int = 5
) -> list[dict]:
    """
    Retrieve document chunks using PostgreSQL full-text search.
    """

    if not question or not question.strip():
        raise ValueError("Search question cannot be empty.")

    if top_k <= 0:
        raise ValueError("top_k must be greater than zero.")

    # Convert the question into a PostgreSQL search query.
    normalized_question = normalize_query(question)

    search_query = func.plainto_tsquery(
        "english",
        normalized_question
    )

    # Calculate relevance using PostgreSQL's ranking function.
    rank = func.ts_rank_cd(
        DocumentChunk.search_vector,
        search_query
    )

    # Build the database query.
    query = (
        db.query(
            DocumentChunk,
            rank.label("keyword_score")
        )
        .filter(
            DocumentChunk.search_vector.op("@@")(search_query)
        )
    )

    # Optionally restrict search to one document.
    if document_id is not None:
        query = query.filter(
            DocumentChunk.document_id == document_id
        )

    # Retrieve the highest-ranked keyword matches.
    results = (
        query
        .order_by(rank.desc())
        .limit(top_k)
        .all()
    )

    # Format results consistently with semantic retrieval.
    return [
        {
            "document_id": str(chunk.document_id),
            "chunk_id": str(chunk.id),
            "chunk_index": chunk.chunk_index,
            "page_number": chunk.page_number,
            "page_end": chunk.page_end,
            "content": chunk.content,
            "keyword_score": round(float(keyword_score), 4)
        }
        for chunk, keyword_score in results
    ]
