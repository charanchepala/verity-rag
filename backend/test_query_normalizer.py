from app.retrieval.query_normalizer import normalize_query


queries = [
    "multi factor authentication",
    "multi-factor authentication",
    "multifactor authentication",
]

for query in queries:
    print(f"Original:   {query}")
    print(f"Normalized: {normalize_query(query)}")
    print("-" * 50)