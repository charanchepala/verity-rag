
import numpy as np

from app.embeddings.embedder import generate_embedding


def cosine_similarity(vector_a, vector_b):
    vector_a = np.array(vector_a)
    vector_b = np.array(vector_b)

    dot_product = np.dot(vector_a, vector_b)

    magnitude_a = np.linalg.norm(vector_a)
    magnitude_b = np.linalg.norm(vector_b)

    return dot_product / (magnitude_a * magnitude_b)


# Test sentences
text_a = "How do I reset my password?"
text_b = "How can I recover my login credentials?"
text_c = "The weather is sunny today."

# Generate embeddings
embedding_a = generate_embedding(text_a)
embedding_b = generate_embedding(text_b)
embedding_c = generate_embedding(text_c)

# Calculate similarities
similarity_ab = cosine_similarity(embedding_a, embedding_b)
similarity_ac = cosine_similarity(embedding_a, embedding_c)

print("Similarity between related sentences:", similarity_ab)
print("Similarity between unrelated sentences:", similarity_ac)

print("\nSimilarity test completed.")
