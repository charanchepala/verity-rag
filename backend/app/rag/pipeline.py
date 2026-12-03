
from sqlalchemy.orm import Session

from app.retrieval.hybrid_search import hybrid_search
from app.generation.answer_generator import generate_answer


DEFAULT_TOP_K = 3


def run_rag_pipeline(
    db: Session,
    question: str,
    document_id: str | None = None,
    top_k: int = DEFAULT_TOP_K
) -> dict:

    if not question or not question.strip():
        raise ValueError("Question cannot be empty.")

    if top_k <= 0:
        raise ValueError("top_k must be greater than zero.")

    question = question.strip()

    # Step 1: Retrieve relevant document chunks.
    retrieved_chunks = hybrid_search(
        db=db,
        question=question,
        document_id=document_id,
        top_k=top_k
    )

    # Step 2: Generate an answer from retrieved evidence.
    result = generate_answer(
        question=question,
        retrieved_chunks=retrieved_chunks
    )

    # Step 3: Attach retrieval metadata.
    result["retrieval"] = {
        "method": "hybrid",
        "requested_top_k": top_k,
        "retrieved_chunk_count": len(retrieved_chunks),
        "document_id": document_id
    }

    return result
