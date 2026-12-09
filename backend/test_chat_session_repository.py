
from uuid import uuid4

from sqlalchemy import select, func

from app.database import SessionLocal
from app.models import User, Document, ChatSession
from app.repositories import chat_session as repo


def get_counts(db):
    return {
        model.__tablename__: db.scalar(
            select(func.count()).select_from(model)
        )
        for model in (User, Document, ChatSession)
    }


def run_tests():

    passed = 0

    def check(name, condition):
        nonlocal passed

        assert condition, name

        passed += 1
        print("[PASS]", name)

    with SessionLocal() as db:

        baseline = get_counts(db)
        db.rollback()

        try:
            owner = User(
                email=f"{uuid4()}@test.local",
                hashed_password="test-disabled",
                is_active=True,
            )

            outsider = User(
                email=f"{uuid4()}@test.local",
                hashed_password="test-disabled",
                is_active=True,
            )

            db.add_all([owner, outsider])
            db.flush()

            document = Document(
                user_id=owner.id,
                filename="temporary-test.pdf",
                file_path="temporary-test.pdf",
                status="uploaded",
            )

            db.add(document)
            db.flush()

            owner_id = owner.id
            outsider_id = outsider.id
            document_id = document.id

            # CREATE

            first = repo.create_chat_session(
                db, owner_id, document_id, "First Chat"
            )

            first_id = first.id

            check("Session created", first_id is not None)
            check("Correct owner", first.user_id == owner_id)
            check("Correct document", first.document_id == document_id)
            check("Correct title", first.title == "First Chat")
            check("Created timestamp", first.created_at is not None)

            second = repo.create_chat_session(
                db, owner_id, document_id
            )

            check("Default title", second.title == "New Chat")

            # GET

            check(
                "Owner lookup",
                repo.get_chat_session(
                    db, first_id, owner_id
                ) is not None,
            )

            check(
                "Unauthorized lookup blocked",
                repo.get_chat_session(
                    db, first_id, outsider_id
                ) is None,
            )

            check(
                "Missing session",
                repo.get_chat_session(
                    db, uuid4(), owner_id
                ) is None,
            )

            # COUNT AND LIST

            check(
                "Owner session count",
                repo.count_chat_sessions(db, owner_id) == 2,
            )

            check(
                "Outsider session count",
                repo.count_chat_sessions(db, outsider_id) == 0,
            )

            sessions = repo.list_chat_sessions(db, owner_id)

            check("List sessions", len(sessions) == 2)

            check(
                "Owner-scoped listing",
                all(s.user_id == owner_id for s in sessions),
            )

            check(
                "Deterministic ordering",
                [s.id for s in sessions] == [
                    s.id for s in sorted(
                        sessions,
                        key=lambda s: (s.updated_at, s.id),
                        reverse=True,
                    )
                ],
            )

            check(
                "Unauthorized listing empty",
                repo.list_chat_sessions(db, outsider_id) == [],
            )

            page1 = repo.list_chat_sessions(
                db, owner_id, limit=1, offset=0
            )

            page2 = repo.list_chat_sessions(
                db, owner_id, limit=1, offset=1
            )

            check("Pagination limit", len(page1) == 1)

            check(
                "Pagination offset",
                len(page2) == 1 and page1[0].id != page2[0].id,
            )

            check(
                "Offset beyond total",
                repo.list_chat_sessions(
                    db, owner_id, offset=10
                ) == [],
            )

            # LOCK

            check(
                "Owner session lock",
                repo.lock_chat_session(
                    db, first_id, owner_id
                ) is not None,
            )

            check(
                "Unauthorized lock blocked",
                repo.lock_chat_session(
                    db, first_id, outsider_id
                ) is None,
            )

            # UPDATE

            updated = repo.update_chat_session_title(
                db, first_id, owner_id, "Renamed Chat"
            )

            check("Title updated", updated.title == "Renamed Chat")

            check(
                "Document remains unchanged",
                updated.document_id == document_id,
            )

            check(
                "Unauthorized rename blocked",
                repo.update_chat_session_title(
                    db, first_id, outsider_id, "Invalid"
                ) is None,
            )

            check(
                "Title remains protected",
                repo.get_chat_session(
                    db, first_id, owner_id
                ).title == "Renamed Chat",
            )

            # TOUCH

            touched = repo.touch_chat_session(
                db, first_id, owner_id
            )

            check(
                "Session activity updated",
                touched.updated_at is not None,
            )

            check(
                "Unauthorized touch blocked",
                repo.touch_chat_session(
                    db, first_id, outsider_id
                ) is None,
            )

            # DELETE

            check(
                "Unauthorized deletion blocked",
                repo.delete_chat_session(
                    db, first_id, outsider_id
                ) is False,
            )

            check(
                "Owner deletion",
                repo.delete_chat_session(
                    db, first_id, owner_id
                ) is True,
            )

            check(
                "Deleted session unavailable",
                repo.get_chat_session(
                    db, first_id, owner_id
                ) is None,
            )

            check(
                "Count after deletion",
                repo.count_chat_sessions(db, owner_id) == 1,
            )

            check(
                "Repeated deletion returns false",
                repo.delete_chat_session(
                    db, first_id, owner_id
                ) is False,
            )

        finally:
            db.rollback()
            print("Transaction rolled back")

    with SessionLocal() as db:
        check(
            "Database record counts restored",
            get_counts(db) == baseline,
        )

    assert passed == 32, passed

    print(f"\nTests passed: {passed}/32")
    print("Final result: PASSED")


if __name__ == "__main__":
    run_tests()
