from sqlalchemy import text
from app.database import engine


with engine.connect() as conn:

    results = conn.execute(
        text("""
            SELECT
                d.id AS document_id,
                COUNT(dc.id) AS chunk_count
            FROM documents d
            LEFT JOIN document_chunks dc
                ON dc.document_id = d.id
            GROUP BY d.id
            ORDER BY chunk_count DESC
        """)
    ).fetchall()

    print("=" * 70)
    print("STORED DOCUMENTS")
    print("=" * 70)

    for row in results:
        print(f"Document ID: {row.document_id}")
        print(f"Chunk count: {row.chunk_count}")
        print("-" * 70)

    print(f"Total documents: {len(results)}")