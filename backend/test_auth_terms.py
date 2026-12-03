from sqlalchemy import text
from app.database import engine


with engine.connect() as conn:

    result = conn.execute(
        text("""
            SELECT
                chunk_index,
                page_number,
                content
            FROM document_chunks
            WHERE content ILIKE '%auth%'
               OR content ILIKE '%MFA%'
               OR content ILIKE '%factor%'
            ORDER BY chunk_index
        """)
    )

    for row in result.fetchall():

        print("\n" + "=" * 70)
        print(f"Chunk: {row[0]} | Page: {row[1]}")
        print("=" * 70)
        print(row[2])