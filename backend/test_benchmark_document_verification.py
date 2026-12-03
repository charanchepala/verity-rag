from sqlalchemy import text
from app.database import engine


DOCUMENT_ID = "406484ef-5a50-4e7f-996c-857b7a90f9e7"


with engine.connect() as conn:

    results = conn.execute(
        text("""
            SELECT
                chunk_index,
                page_number,
                LEFT(content, 150) AS preview
            FROM document_chunks
            WHERE document_id = :document_id
            ORDER BY chunk_index
        """),
        {"document_id": DOCUMENT_ID}
    ).fetchall()

    print("=" * 75)
    print("BENCHMARK DOCUMENT VERIFICATION")
    print("=" * 75)

    print(f"Document ID: {DOCUMENT_ID}")
    print(f"Total chunks: {len(results)}")

    for row in results:

        print("\n" + "-" * 75)
        print(f"Chunk index: {row.chunk_index}")
        print(f"Page number: {row.page_number}")
        print(f"Preview: {row.preview}")