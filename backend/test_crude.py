from app.database import SessionLocal
from app.models import User, Document, ChatSession


db = SessionLocal()

try:
    # 1. Create a test user
    user = User(
        email="crud_test@example.com",
        hashed_password="dummy_test_hash"
    )

    db.add(user)
    db.flush()

    # 2. Create a document linked to the user
    document = Document(
        user_id=user.id,
        filename="test.pdf",
        file_path="uploads/test.pdf"
    )

    db.add(document)

    # 3. Create a chat session linked to the user
    chat = ChatSession(
        user_id=user.id,
        title="CRUD Test"
    )

    db.add(chat)
    db.flush()

    # 4. Read the records back
    print("User:", user.email)
    print("Document:", document.filename)
    print("Chat:", chat.title)

    print("\nCRUD operations successful!")

finally:
    # Roll back so test data is not permanently stored
    db.rollback()
    db.close()