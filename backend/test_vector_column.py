from sqlalchemy import text
from app.database import engine


with engine.connect() as connection:

    result = connection.execute(
        text("""
            SELECT atttypmod
            FROM pg_attribute
            WHERE attrelid = 'document_chunks'::regclass
            AND attname = 'embedding'
        """)
    )

    print("Vector dimension:", result.scalar())