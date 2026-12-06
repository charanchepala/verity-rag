
from sqlalchemy.orm import Session

from app.models import DocumentChunk
from app.embeddings.embedder import generate_embedding


def search_similar_chunks(
    db: Session,
    question: str,
    document_id: str | None = None,
    top_k: int = 5
) -> list[dict]:
    """
    Retrieve the most semantically relevant document chunks.
    """

    if not question or not question.strip():
        raise ValueError("Search question cannot be empty.")

    if top_k <= 0:
        raise ValueError("top_k must be greater than zero.")

    # 1. Convert the question into a vector
    query_embedding = generate_embedding(question)

    # 2. Calculate cosine distance in PostgreSQL
    distance = DocumentChunk.embedding.cosine_distance(
        query_embedding
    )

    # 3. Build the database query
    query = (
        db.query(
            DocumentChunk,
            distance.label("cosine_distance")
        )
        .filter(DocumentChunk.embedding.is_not(None))
    )

    # 4. Optionally restrict search to one document
    if document_id is not None:
        query = query.filter(
            DocumentChunk.document_id == document_id
        )

    # 5. Retrieve the nearest chunks
    results = (
        query
        .order_by(distance)
        .limit(top_k)
        .all()
    )

    # 6. Format the results
    return [
        {
            "document_id": str(chunk.document_id),
            "chunk_id": str(chunk.id),
            "chunk_index": chunk.chunk_index,
            "page_number": chunk.page_number,
            "page_end": chunk.page_end,
            "content": chunk.content,
            "similarity": round(1 - cosine_distance, 4)
        }
        for chunk, cosine_distance in results
    ]
