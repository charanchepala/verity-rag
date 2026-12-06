
import shutil
import uuid
from pathlib import Path

from fastapi import APIRouter, UploadFile, File, HTTPException

from app.database import SessionLocal
from app.models import User, Document
from app.ingestion.pdf_extractor import extract_pdf_pages
from app.models import User, Document, DocumentChunk
from app.ingestion.chunker import chunk_pages
from app.embeddings.embedder import embed_chunks


router = APIRouter(
    prefix="/documents",
    tags=["Documents"]
)

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# Temporary development user.
# Authentication will replace this later.
DEV_USER_ID = uuid.UUID(
    "6af91f41-72bc-438e-bfea-34f17dc3b1f4"
)


@router.post("/upload")
def upload_document(file: UploadFile = File(...)):

    db = SessionLocal()
    file_path = None

    try:
        # 1. Validate file extension
        if Path(file.filename or "").suffix.lower() != ".pdf":
            raise HTTPException(
                status_code=400,
                detail="Only PDF files are allowed."
            )

        # 2. Verify development user exists
        user = db.get(User, DEV_USER_ID)

        if not user:
            raise HTTPException(
                status_code=500,
                detail="Development user not found."
            )

        # 3. Generate unique filename
        unique_filename = f"{uuid.uuid4()}.pdf"
        file_path = UPLOAD_DIR / unique_filename

        # 4. Save uploaded PDF
        with file_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        # 5. Extract PDF text
        pages = extract_pdf_pages(file_path)

        # 6. Split extracted pages into overlapping chunks
        chunks = chunk_pages(pages)

        print(f"Generated {len(chunks)} chunks")

        # 6. Create database record
        document = Document(
            user_id=user.id,
            filename=file.filename,
            file_path=str(file_path),
            status="uploaded"
        )

        db.add(document)
        db.flush()

        # Save generated chunks
        chunk_records = []


        for chunk in chunks:
            chunk_record = DocumentChunk(
                document_id=document.id,
                content=chunk["content"],
                page_number=chunk["page_number"],
                page_end=chunk["page_end"],
                chunk_index=chunk["chunk_index"]
            )

            chunk_records.append(chunk_record)


        db.add_all(chunk_records)
        db.flush()

        # Generate embeddings and assign them to chunk records
        embedded_count = embed_chunks(chunk_records)

        print(f"Generated embeddings for {embedded_count} chunks")

        db.commit()
        db.refresh(document)

        # 7. Return response
        return {
            "message": "PDF uploaded and processed successfully",
            "document_id": str(document.id),
            "user_id": str(document.user_id),
            "filename": document.filename,
            "stored_filename": unique_filename,
            "status": document.status,
            "page_count": len(pages),
            "chunk_count": len(chunks)
        }

    except HTTPException:
        db.rollback()

        if file_path:
            file_path.unlink(missing_ok=True)

        raise

    except (ValueError, FileNotFoundError) as error:
        db.rollback()

        if file_path:
            file_path.unlink(missing_ok=True)

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:
        db.rollback()

        if file_path:
            file_path.unlink(missing_ok=True)

        raise HTTPException(
            status_code=500,
            detail="Failed to upload and save PDF."
        )

    finally:
        file.file.close()
        db.close()
