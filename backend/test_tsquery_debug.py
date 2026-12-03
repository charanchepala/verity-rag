
from sqlalchemy import text

from app.database import engine


queries = [
    "multi factor authentication",
    "MFA",
    "PostgreSQL transactions and backups",
    "machine learning embeddings",
]

with engine.connect() as conn:

    for query in queries:

        print("\n" + "=" * 65)
        print("QUERY:", query)
        print("=" * 65)

        result = conn.execute(
            text("""
                SELECT
                    plainto_tsquery('english', :query)::text
            """),
            {"query": query}
        )

        print("Parsed query:", result.scalar())

        result = conn.execute(
            text("""
                SELECT
                    chunk_index,
                    page_number,
                    ts_headline(
                        'english',
                        content,
                        plainto_tsquery('english', :query),
                        'MaxWords=20, MinWords=10'
                    )
                FROM document_chunks
                WHERE search_vector @@
                    plainto_tsquery('english', :query)
                ORDER BY ts_rank_cd(
                    search_vector,
                    plainto_tsquery('english', :query)
                ) DESC
                LIMIT 3
            """),
            {"query": query}
        )

        for row in result.fetchall():
            print("\nChunk:", row[0], "| Page:", row[1])
            print("Matched text:", row[2])
