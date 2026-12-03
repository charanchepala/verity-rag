
import uuid

from app.database import SessionLocal
from app.models import DocumentChunk
from app.embeddings.embedder import generate_embedding


DOCUMENT_ID = uuid.UUID(
    "4c9ae304-bbac-468a-b2b5-b6b7038d623f"
)

db = SessionLocal()

try:
    chunks = (
        db.query(DocumentChunk)
        .filter(DocumentChunk.document_id == DOCUMENT_ID)
        .order_by(DocumentChunk.chunk_index)
        .all()
    )

    if not chunks:
        raise ValueError("No chunks found for this document.")

    for chunk in chunks:

        embedding = generate_embedding(chunk.content)

        chunk.embedding = embedding

        print(
            f"Chunk {chunk.chunk_index}: "
            f"{len(embedding)} dimensions generated"
        )

    db.commit()

    print("\nEmbeddings saved successfully!")

except Exception:
    db.rollback()
    raise

finally:
    db.close()
