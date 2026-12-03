
import logging

from contextlib import asynccontextmanager
from time import perf_counter

from fastapi import FastAPI, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db, SessionLocal, engine
from app.embeddings.embedder import generate_embedding
from app.api.routes.documents import router as documents_router


logger = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(app: FastAPI):

    startup_start = perf_counter()

    logger.info("Starting VerityRAG initialization...")

    try:

        # Step 1: Verify database connectivity.
        start = perf_counter()

        with SessionLocal() as db:
            result = db.execute(text("SELECT 1")).scalar()

            if result != 1:
                raise RuntimeError(
                    "Database connectivity verification failed."
                )

        logger.info(
            "Database connection verified in %.4f seconds.",
            perf_counter() - start
        )

        # Step 2: Warm up the embedding model.
        start = perf_counter()

        embedding = generate_embedding(
            "VerityRAG embedding model warm-up."
        )

        if len(embedding) != 384:
            raise RuntimeError(
                "Unexpected embedding dimensions."
            )

        logger.info(
            "Embedding model warmed up in %.4f seconds.",
            perf_counter() - start
        )

        logger.info(
            "Embedding dimensions: %s",
            len(embedding)
        )

        logger.info(
            "VerityRAG initialization completed in %.4f seconds.",
            perf_counter() - startup_start
        )

        logger.info("VerityRAG is ready to accept requests.")

        yield

    finally:

        engine.dispose()

        logger.info("Database connection pool disposed.")


app = FastAPI(
    title="VerityRAG API",
    description="Verified RAG Knowledge Assistant",
    version="1.0.0",
    lifespan=lifespan
)


app.include_router(
    documents_router,
    prefix="/api"
)


@app.get("/")
def home():

    return {
        "message": "Welcome to VerityRAG",
        "status": "running"
    }


@app.get("/health")
def health():

    return {
        "status": "healthy"
    }


@app.get("/health/database")
def database_health(db: Session = Depends(get_db)):

    db.execute(text("SELECT 1"))

    return {
        "status": "connected",
        "database": "PostgreSQL",
        "vector_extension": "pgvector"
    }
