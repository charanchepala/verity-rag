
from app.database import SessionLocal
from app.retrieval.search import search_similar_chunks
from app.retrieval.sparse_search import search_keyword_chunks
from app.retrieval.hybrid_search import hybrid_search


queries = [
    "password recovery",
    "PostgreSQL transactions and backups",
    "cloud infrastructure services",
    "multi factor authentication",
    "machine learning embeddings",
]

db = SessionLocal()

try:
    for question in queries:

        print("\n" + "=" * 75)
        print("QUERY:", question)
        print("=" * 75)

        semantic = search_similar_chunks(
            db, question, top_k=5
        )

        keyword = search_keyword_chunks(
            db, question, top_k=5
        )

        hybrid = hybrid_search(
            db, question, top_k=5
        )

        print("\nSEMANTIC TOP 3")
        for result in semantic[:3]:
            print(
                result["chunk_index"],
                "| Page:", result["page_number"]
            )

        print("\nKEYWORD TOP 3")
        for result in keyword[:3]:
            print(
                result["chunk_index"],
                "| Page:", result["page_number"]
            )

        print("\nHYBRID TOP 3")
        for result in hybrid[:3]:
            print(
                result["chunk_index"],
                "| Page:", result["page_number"],
                "| Score:", round(result["rrf_score"], 6)
            )

finally:
    db.close()
