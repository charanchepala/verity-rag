
from sqlalchemy import text

from app.database import engine


DOCUMENT_ID = "7ba4b8fd-21a6-4b8f-a8f1-3704225ae16c"

query = text("""
    SELECT
        chunk_index,
        page_number,
        embedding IS NOT NULL AS has_embedding,
        vector_dims(embedding) AS dimensions
    FROM document_chunks
    WHERE document_id = :document_id
    ORDER BY chunk_index
""")

with engine.connect() as connection:

    results = connection.execute(
        query,
        {"document_id": DOCUMENT_ID}
    )

    rows = results.fetchall()

    print("Embedding verification")
    print("-" * 50)

    for row in rows:
        print(
            f"Chunk: {row.chunk_index} | "
            f"Page: {row.page_number} | "
            f"Stored: {row.has_embedding} | "
            f"Dimensions: {row.dimensions}"
        )

    print("-" * 50)
    print("Total chunks:", len(rows))
    print(
        "Chunks with embeddings:",
        sum(1 for row in rows if row.has_embedding)
    )
