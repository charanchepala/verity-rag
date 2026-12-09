
import logging

from contextlib import asynccontextmanager
from time import perf_counter

from fastapi import FastAPI, Depends, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db, SessionLocal, engine
from app.embeddings.embedder import generate_embedding
from app.api.routes.documents import router as documents_router
from app.api.routes.auth import router as auth_router
from app.api.routes.chat import router as chat_router
from app.api.routes.workspace import router as workspace_router
from app.core.config import settings
from app.services.exceptions import ServiceError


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
app.include_router(auth_router, prefix="/api")
app.include_router(chat_router, prefix="/api")
app.include_router(workspace_router, prefix="/api")
if settings.CORS_ORIGINS:
    if "*" in settings.CORS_ORIGINS:
        raise ValueError("Credentialed CORS requires explicit origins.")
    app.add_middleware(
        CORSMiddleware, allow_origins=settings.CORS_ORIGINS, allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-Verity-Client"],
    )


@app.middleware("http")
async def prevent_private_response_caching(request: Request, call_next):
    if request.method == "POST" and request.url.path.rstrip("/") == "/api/documents/upload":
        raw_length = request.headers.get("content-length")
        if raw_length is not None:
            try:
                length = int(raw_length)
                if length < 0:
                    raise ValueError()
            except ValueError:
                return JSONResponse(
                    status_code=400, content={"code": "http_400", "detail": "Invalid request length."},
                    headers={"Cache-Control": "no-store"},
                )
            if length > settings.MAX_UPLOAD_BYTES + 64 * 1024:
                return JSONResponse(
                    status_code=413, content={"code": "http_413", "detail": "PDF exceeds the upload size limit."},
                    headers={"Cache-Control": "no-store"},
                )
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError):
    return JSONResponse(status_code=422, content={"code": "validation_error", "detail": [
        {"loc": error["loc"], "type": error["type"], "msg": error["msg"]}
        for error in exc.errors()
    ]})


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail, "code": f"http_{exc.status_code}"},
        headers=exc.headers,
    )


@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500, content={"code": "internal_error", "detail": "The request could not be completed."},
        headers={"Cache-Control": "no-store"},
    )


@app.exception_handler(ServiceError)
async def service_error(request: Request, exc: ServiceError):
    status = {
        "user_not_found": 401,
        "inactive_user": 403,
        "document_not_found": 404,
        "document_not_ready": 409,
        "chat_session_not_found": 404,
        "rag_execution_failed": 503,
    }.get(exc.code, 500)
    return JSONResponse(
        status_code=status,
        content={"detail": exc.default_message, "code": exc.code},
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

    vector_enabled = db.scalar(text(
        "SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector')"
    ))
    if not vector_enabled:
        raise HTTPException(503, "The database vector extension is unavailable.")

    return {
        "status": "connected",
        "database": "PostgreSQL",
        "vector_extension": "pgvector"
    }
