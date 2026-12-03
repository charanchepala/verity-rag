
from app.database import SessionLocal
from app.models import DocumentChunk
import uuid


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

    print("Document ID:", DOCUMENT_ID)
    print("Total chunks saved:", len(chunks))
    print("-" * 60)

    for chunk in chunks:
        print("Chunk ID:", chunk.id)
        print("Chunk Index:", chunk.chunk_index)
        print("Page Number:", chunk.page_number)
        print("Content:", chunk.content)
        print("-" * 60)

finally:
    db.close()
