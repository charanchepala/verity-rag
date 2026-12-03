from fastapi import FastAPI, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db

from app.api.routes.documents import router as documents_router


app = FastAPI(
    title="VerityRAG API",
    description="Verified RAG Knowledge Assistant",
    version="1.0.0"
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