from app.database import SessionLocal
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

        results = hybrid_search(
            db=db,
            question=question,
            top_k=5
        )

        for result in results:
            print(
                f"\nPage: {result['page_number']}"
                f"\nChunk: {result['chunk_index']}"
                f"\nRRF Score: {result['rrf_score']:.6f}"
                f"\nSemantic Rank: {result['semantic_rank']}"
                f"\nKeyword Rank: {result['keyword_rank']}"
                f"\nContent: {result['content'][:250]}"
            )

finally:
    db.close()