from sqlalchemy import text
from app.database import engine


queries = [
    "multi factor authentication",
    "multifactor authentication",
    "MFA",
    "authentication",
    "multifactor",
]

with engine.connect() as conn:

    for query in queries:

        result = conn.execute(
            text("""
                SELECT
                    plainto_tsquery('english', :query)::text,
                    COUNT(*)
                FROM document_chunks
                WHERE search_vector @@
                    plainto_tsquery('english', :query)
            """),
            {"query": query}
        )

        parsed_query, match_count = result.fetchone()

        print("\n" + "=" * 60)
        print("Input:", query)
        print("Parsed query:", parsed_query)
        print("Matching chunks:", match_count)