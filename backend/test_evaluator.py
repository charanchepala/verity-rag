from app.retrieval.evaluator import (
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
)


retrieved = [8, 7, 9, 10, 1]
relevant = [8, 9]

print("Precision@3:", precision_at_k(retrieved, relevant, 3))
print("Recall@3:", recall_at_k(retrieved, relevant, 3))
print("Reciprocal Rank:", reciprocal_rank(retrieved, relevant))