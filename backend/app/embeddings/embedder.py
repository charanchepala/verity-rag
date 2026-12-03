
from fastembed import TextEmbedding
from app.database import SessionLocal

def embed_chunks(chunks: list) -> int:
    """
    Generate and save embeddings for database chunk records.

    Returns the number of chunks updated.
    """

    if not chunks:
        return 0

    texts = [chunk.content for chunk in chunks]

    embeddings = generate_embeddings(texts)

    for chunk, embedding in zip(chunks, embeddings):
        chunk.embedding = embedding

    return len(chunks)


MODEL_NAME = "BAAI/bge-small-en-v1.5"

# Load the embedding model
model = TextEmbedding(
    model_name=MODEL_NAME
)


def generate_embedding(text: str) -> list[float]:
    """Convert text into a 384-dimensional embedding."""

    if not text or not text.strip():
        raise ValueError("Text cannot be empty.")

    embeddings = list(
        model.embed([text])
    )

    return embeddings[0].tolist()


def generate_embeddings(texts: list[str]) -> list[list[float]]:
    """Generate embeddings for multiple text chunks."""

    if not texts:
        return []

    if any(not text or not text.strip() for text in texts):
        raise ValueError("Texts cannot contain empty values.")

    embeddings = model.embed(texts)

    return [
        embedding.tolist()
        for embedding in embeddings
    ]
