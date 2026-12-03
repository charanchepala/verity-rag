from sqlalchemy import text
from app.database import engine


try:
    with engine.connect() as connection:

        # Test basic PostgreSQL connection
        result = connection.execute(
            text("SELECT 1")
        ).scalar_one()

        print("PostgreSQL connection successful:", result)

        # Test pgvector extension
        vector_result = connection.execute(
            text("SELECT '[1,2,3]'::vector")
        ).scalar_one()

        print("pgvector extension working:", vector_result)

except Exception as error:
    print("Database connection failed:")
    print(error)