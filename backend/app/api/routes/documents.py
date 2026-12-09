
import uuid
from datetime import datetime, timezone
from pathlib import Path
from threading import BoundedSemaphore
from typing import Annotated

from fastapi import APIRouter, UploadFile, File, HTTPException, Query, Response
from sqlalchemy import select

from app.api.auth import CurrentUser, Database
from app.core.config import settings
from app.ingestion.pdf_extractor import extract_pdf_pages
from app.models import ChatSession, Document, DocumentChunk
from app.ingestion.chunker import chunk_pages
from app.embeddings.embedder import embed_chunks


router = APIRouter(
    prefix="/documents",
    tags=["Documents"]
)

UPLOAD_DIR = Path("uploads")
indexing_slots = BoundedSemaphore(2)
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]
has_embeddings = select(DocumentChunk.id).where(
    DocumentChunk.document_id == Document.id,
    DocumentChunk.embedding.is_not(None),
).exists()


def document_summary(document: Document, indexed: bool) -> dict:
    return {
        "document_id": document.id,
        "filename": document.filename,
        "status": ("ready" if indexed else "not indexed") if document.status == "uploaded" else document.status,
        "created_at": document.created_at,
    }


@router.get("")
def list_documents(db: Database, user_id: CurrentUser, limit: Limit = 20, offset: Offset = 0):
    documents = db.execute(
        select(Document, has_embeddings).where(Document.user_id == user_id, Document.deleted_at.is_(None))
        .order_by(Document.created_at.desc(), Document.id.desc())
        .offset(offset).limit(limit + 1)
    ).all()
    return {
        "items": [document_summary(document, indexed) for document, indexed in documents[:limit]],
        "has_more": len(documents) > limit,
    }


@router.get("/{document_id}")
def get_document(document_id: uuid.UUID, db: Database, user_id: CurrentUser):
    record = db.execute(select(Document, has_embeddings).where(
        Document.id == document_id,
        Document.user_id == user_id,
        Document.deleted_at.is_(None),
    )).one_or_none()
    if record is None:
        raise HTTPException(404, "Document not found.")
    return document_summary(*record)


@router.delete("/{document_id}", status_code=204)
def delete_document(document_id: uuid.UUID, db: Database, user_id: CurrentUser):
    document = db.scalar(select(Document).where(
        Document.id == document_id, Document.user_id == user_id,
        Document.deleted_at.is_(None),
    ).with_for_update())
    if document is None:
        raise HTTPException(404, "Document not found.")
    if db.scalar(select(ChatSession.id).where(ChatSession.document_id == document_id).limit(1)):
        raise HTTPException(409, "Delete conversations linked to this document first.")
    document.deleted_at = datetime.now(timezone.utc)
    db.commit()
    return Response(status_code=204)


@router.post("/upload", status_code=201)
def upload_document(db: Database, user_id: CurrentUser, file: UploadFile = File(...)):
    if not indexing_slots.acquire(blocking=False):
        raise HTTPException(429, "Document indexing is busy. Try again shortly.")
    file_path = None
    committed = False

    try:
        filename = (file.filename or "").replace("\\", "/").rsplit("/", 1)[-1]
        if len(filename) > 255 or Path(filename).suffix.lower() != ".pdf":
            raise HTTPException(
                status_code=400,
                detail="Only PDF files are allowed."
            )

        if b"%PDF-" not in file.file.read(1024):
            raise HTTPException(400, "Invalid PDF file.")
        file.file.seek(0)
        db.rollback()
        UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        unique_filename = f"{uuid.uuid4()}.pdf"
        size = 0
        destination = UPLOAD_DIR / unique_filename
        with destination.open("xb") as buffer:
            file_path = destination
            while block := file.file.read(1024 * 1024):
                size += len(block)
                if size > settings.MAX_UPLOAD_BYTES:
                    raise HTTPException(413, "PDF exceeds the upload size limit.")
                buffer.write(block)

        # 5. Extract PDF text
        pages = extract_pdf_pages(file_path, max_pages=settings.MAX_UPLOAD_PAGES)

        # 6. Split extracted pages into overlapping chunks
        chunks = chunk_pages(pages)

        if not chunks:
            raise HTTPException(400, "PDF contains no indexable text.")

        # 6. Create database record
        document = Document(
            id=uuid.uuid4(),
            user_id=user_id,
            filename=filename,
            file_path=str(file_path),
            status="uploaded"
        )

        chunk_records = [
            DocumentChunk(
                document_id=document.id,
                content=chunk["content"],
                page_number=chunk["page_number"],
                page_end=chunk["page_end"],
                chunk_index=chunk["chunk_index"]
            )
            for chunk in chunks
        ]

        # Generate embeddings and assign them to chunk records
        embedded_count = embed_chunks(chunk_records)

        if embedded_count != len(chunk_records):
            raise RuntimeError("Incomplete document embeddings")

        db.add(document)
        db.flush()
        db.add_all(chunk_records)

        # 7. Return response
        response = {
            "message": "PDF uploaded and processed successfully",
            "document_id": str(document.id),
            "user_id": str(document.user_id),
            "filename": document.filename,
            "stored_filename": unique_filename,
            "status": document.status,
            "page_count": len(pages),
            "chunk_count": len(chunks)
        }
        db.commit()
        committed = True
        return response

    except HTTPException:
        raise

    except (ValueError, FileNotFoundError):
        raise HTTPException(400, "Unable to read the PDF.") from None

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Failed to upload and save PDF."
        ) from None

    finally:
        try:
            if not committed:
                db.rollback()
                if file_path:
                    file_path.unlink(missing_ok=True)
            file.file.close()
        finally:
            indexing_slots.release()
