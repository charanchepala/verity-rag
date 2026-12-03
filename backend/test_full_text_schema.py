
from sqlalchemy import text
from app.database import engine

with engine.connect() as conn:

    print("COLUMN")
    result = conn.execute(text("""
        SELECT column_name, data_type, is_generated
        FROM information_schema.columns
        WHERE table_name = 'document_chunks'
        AND column_name = 'search_vector'
    """))

    print(result.fetchall())

    print("\nINDEX")
    result = conn.execute(text("""
        SELECT indexname, indexdef
        FROM pg_indexes
        WHERE tablename = 'document_chunks'
        AND indexname = 'ix_document_chunks_search_vector'
    """))

    print(result.fetchall())

    print("\nPOPULATED ROWS")
    result = conn.execute(text("""
        SELECT COUNT(*)
        FROM document_chunks
        WHERE search_vector IS NOT NULL
    """))

    print(result.scalar())
