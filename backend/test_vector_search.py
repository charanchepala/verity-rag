
from app.database import SessionLocal
from app.retrieval.search import search_similar_chunks

QUESTION = "What are text embeddings, how do embedding models convert text into vectors, and how are vectors used for semantic search?"

DOCUMENT_ID = "406484ef-5a50-4e7f-996c-857b7a90f9e7"


db = SessionLocal()

try:
    results = search_similar_chunks(
        db=db,
        question=QUESTION,
        document_id=DOCUMENT_ID,
        top_k=5
    )

    print("\nSemantic Search Results")
    print("=" * 50)

    for result in results:
        print("\n------------------------------")
        print("Document ID:", result["document_id"])
        print("Chunk ID:", result["chunk_id"])
        print("Chunk:", result["chunk_index"])
        print("Page:", result["page_number"])
        print("Similarity:", result["similarity"])
        print("Content:", result["content"])

    print("\nTotal results:", len(results))

finally:
    db.close()
