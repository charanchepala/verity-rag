
from app.database import SessionLocal
from app.retrieval.sparse_search import search_keyword_chunks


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
        print("\n" + "=" * 70)
        print("QUERY:", question)
        print("=" * 70)

        results = search_keyword_chunks(
            db=db,
            question=question,
            top_k=3
        )

        print("Results:", len(results))

        for result in results:
            print(
                f"\nPage: {result['page_number']}"
                f"\nChunk: {result['chunk_index']}"
                f"\nKeyword score: {result['keyword_score']}"
                f"\nContent: {result['content'][:250]}"
            )

finally:
    db.close()
