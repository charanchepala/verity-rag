
from app.embeddings.embedder import (
    generate_embedding,
    generate_embeddings
)


# Test 1: Single text embedding
text = "This is page one of VerityRAG."

embedding = generate_embedding(text)

print("Test 1: Single embedding")
print("Vector dimensions:", len(embedding))
print("First 5 values:", embedding[:5])


# Test 2: Multiple text embeddings
texts = [
    "How do I reset my password?",
    "How can I recover my login credentials?",
    "The weather is sunny today."
]

embeddings = generate_embeddings(texts)

print("\nTest 2: Batch embeddings")
print("Total embeddings:", len(embeddings))

for index, vector in enumerate(embeddings):
    print(
        f"Embedding {index}: "
        f"{len(vector)} dimensions"
    )


print("\nEmbedding tests completed.")
