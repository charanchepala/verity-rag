from app.retrieval.hybrid_search import reciprocal_rank_fusion


semantic_results = [
    {"chunk_id": "A", "content": "Chunk A", "similarity": 0.92},
    {"chunk_id": "B", "content": "Chunk B", "similarity": 0.85},
    {"chunk_id": "C", "content": "Chunk C", "similarity": 0.78},
]

keyword_results = [
    {"chunk_id": "B", "content": "Chunk B", "keyword_score": 0.15},
    {"chunk_id": "D", "content": "Chunk D", "keyword_score": 0.10},
    {"chunk_id": "A", "content": "Chunk A", "keyword_score": 0.08},
]

results = reciprocal_rank_fusion(
    semantic_results=semantic_results,
    keyword_results=keyword_results,
    top_k=5
)

print("HYBRID RESULTS")
print("=" * 60)

for result in results:
    print(
        f"Chunk: {result['chunk_id']} | "
        f"RRF: {result['rrf_score']:.6f} | "
        f"Semantic rank: {result['semantic_rank']} | "
        f"Keyword rank: {result['keyword_rank']}"
    )