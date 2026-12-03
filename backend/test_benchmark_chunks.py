from app.database import SessionLocal
from app.models import DocumentChunk

db = SessionLocal()

try:
    chunks = (
        db.query(DocumentChunk)
        .filter(DocumentChunk.chunk_index.in_([4, 5, 6, 8, 9, 10]))
        .order_by(DocumentChunk.chunk_index)
        .all()
    )

    for chunk in chunks:
        print(f"\n{'=' * 70}")
        print(f"CHUNK: {chunk.chunk_index} | PAGE: {chunk.page_number}")
        print("=" * 70)
        print(chunk.content)

finally:
    db.close()