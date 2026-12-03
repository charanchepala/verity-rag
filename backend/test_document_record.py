
from app.database import SessionLocal
from app.models import Document

db = SessionLocal()

try:
    documents = db.query(Document).all()

    for document in documents:
        print("Document ID:", document.id)
        print("User ID:", document.user_id)
        print("Filename:", document.filename)
        print("File path:", document.file_path)
        print("Status:", document.status)
        print("-" * 40)

finally:
    db.close()
