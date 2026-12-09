
from uuid import uuid4

from sqlalchemy import select, func, delete

from app.database import SessionLocal

from app.models.user import User
from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.models.chat_session import ChatSession
from app.models.chat_message import ChatMessage

from app.schemas.chat_session import (
    ChatSessionCreate,
    ChatSessionUpdate,
)

from app.schemas.chat_message import ChatPaginationParams

from app.services import chat_service as service

from app.services.exceptions import (
    UserNotFoundError,
    InactiveUserError,
    DocumentNotFoundError,
    DocumentNotReadyError,
    ChatSessionNotFoundError,
)


def get_counts(db):
    models = (
        User,
        Document,
        DocumentChunk,
        ChatSession,
        ChatMessage,
    )

    return tuple(
        db.execute(
            select(func.count()).select_from(model)
        ).scalar_one()
        for model in models
    )


def run_tests():

    passed = 0

    def check(name, condition):
        nonlocal passed

        assert condition, name

        passed += 1
        print(f"[PASS] {name}")

    def expect_error(name, exception, operation):
        try:
            operation()
        except exception:
            check(name, True)
        else:
            raise AssertionError(
                f"{name}: expected {exception.__name__}"
            )

    owner_id = uuid4()
    outsider_id = uuid4()
    inactive_id = uuid4()

    ready_id = uuid4()
    empty_id = uuid4()
    unembedded_id = uuid4()
    blank_id = uuid4()

    test_user_ids = [
        owner_id,
        outsider_id,
        inactive_id,
    ]

    test_document_ids = [
        ready_id,
        empty_id,
        unembedded_id,
        blank_id,
    ]

    with SessionLocal() as db:
        baseline = get_counts(db)

    try:
        # --------------------------------------------
        # TEMPORARY DATABASE FIXTURES
        # --------------------------------------------

        with SessionLocal() as db:

            for user_id in test_user_ids:
                db.add(
                    User(
                        id=user_id,
                        email=f"{user_id}@test.local",
                        hashed_password="test-disabled",
                        is_active=user_id != inactive_id,
                    )
                )

            db.flush()

            for document_id in test_document_ids:
                db.add(
                    Document(
                        id=document_id,
                        user_id=owner_id,
                        filename="service-test.pdf",
                        file_path="test-only.pdf",
                        status="uploaded",
                    )
                )

            db.flush()

            for document_id, content, embedding in [
                (
                    ready_id,
                    "PostgreSQL supports transactions.",
                    [1.0] + [0.0] * 383,
                ),
                (
                    unembedded_id,
                    "Unembedded document content.",
                    None,
                ),
                (
                    blank_id,
                    " \t\n ",
                    [1.0] + [0.0] * 383,
                ),
            ]:
                db.add(
                    DocumentChunk(
                        document_id=document_id,
                        content=content,
                        page_number=1,
                        page_end=1,
                        chunk_index=0,
                        embedding=embedding,
                    )
                )

            db.commit()

        with SessionLocal() as db:

            pagination = ChatPaginationParams()

            payload = ChatSessionCreate(
                document_id=ready_id,
                title="Service Test",
            )

            # ----------------------------------------
            # USER VALIDATION: 2
            # ----------------------------------------

            expect_error(
                "Missing user rejected",
                UserNotFoundError,
                lambda: service.create_session(
                    db, uuid4(), payload
                ),
            )

            expect_error(
                "Inactive user rejected",
                InactiveUserError,
                lambda: service.create_session(
                    db, inactive_id, payload
                ),
            )

            # ----------------------------------------
            # DOCUMENT VALIDATION: 4
            # ----------------------------------------

            expect_error(
                "Missing document rejected",
                DocumentNotFoundError,
                lambda: service.create_session(
                    db,
                    owner_id,
                    ChatSessionCreate(document_id=uuid4()),
                ),
            )

            expect_error(
                "Foreign document rejected",
                DocumentNotFoundError,
                lambda: service.create_session(
                    db, outsider_id, payload
                ),
            )

            expect_error(
                "Empty document rejected",
                DocumentNotReadyError,
                lambda: service.create_session(
                    db,
                    owner_id,
                    ChatSessionCreate(document_id=empty_id),
                ),
            )

            for invalid_id in (unembedded_id, blank_id):
                try:
                    service.create_session(
                        db,
                        owner_id,
                        ChatSessionCreate(
                            document_id=invalid_id
                        ),
                    )
                except DocumentNotReadyError:
                    pass
                else:
                    raise AssertionError(
                        "Invalid indexed content accepted"
                    )

            check(
                "Unembedded and blank content rejected",
                True,
            )

            # ----------------------------------------
            # SESSION CREATION: 5
            # ----------------------------------------

            first = service.create_session(
                db, owner_id, payload
            )

            check(
                "Session owner correct",
                first.user_id == owner_id,
            )

            check(
                "Session document correct",
                first.document_id == ready_id,
            )

            check(
                "Session title correct",
                first.title == "Service Test",
            )

            check(
                "Session timestamps available",
                first.created_at is not None
                and first.updated_at is not None,
            )

            with SessionLocal() as independent_db:
                persisted = independent_db.get(
                    ChatSession, first.id
                )

                check(
                    "Session committed to database",
                    persisted is not None,
                )

            # ----------------------------------------
            # SESSION RETRIEVAL: 3
            # ----------------------------------------

            retrieved = service.get_session(
                db, owner_id, first.id
            )

            check(
                "Owner session retrieval",
                retrieved.id == first.id,
            )

            expect_error(
                "Foreign session retrieval blocked",
                ChatSessionNotFoundError,
                lambda: service.get_session(
                    db, outsider_id, first.id
                ),
            )

            expect_error(
                "Missing session rejected",
                ChatSessionNotFoundError,
                lambda: service.get_session(
                    db, owner_id, uuid4()
                ),
            )

            # ----------------------------------------
            # SESSION LISTING: 5
            # ----------------------------------------

            second = service.create_session(
                db,
                owner_id,
                ChatSessionCreate(
                    document_id=ready_id,
                    title="Second Session",
                ),
            )

            result = service.list_sessions(
                db, owner_id, pagination
            )

            check(
                "Session listing total",
                result.total == 2,
            )

            check(
                "Session listing order",
                [item.id for item in result.items]
                == [second.id, first.id],
            )

            page = service.list_sessions(
                db,
                owner_id,
                ChatPaginationParams(
                    limit=1, offset=1
                ),
            )

            check(
                "Session pagination",
                len(page.items) == 1
                and page.items[0].id == first.id
                and page.total == 2,
            )

            empty_page = service.list_sessions(
                db,
                owner_id,
                ChatPaginationParams(offset=100),
            )

            check(
                "Offset beyond total",
                empty_page.items == []
                and empty_page.total == 2,
            )

            outsider_sessions = service.list_sessions(
                db, outsider_id, pagination
            )

            check(
                "Foreign sessions excluded",
                outsider_sessions.total == 0
                and outsider_sessions.items == [],
            )

            # ----------------------------------------
            # SESSION RENAMING: 3
            # ----------------------------------------

            renamed = service.rename_session(
                db,
                owner_id,
                first.id,
                ChatSessionUpdate(
                    title="Renamed Session"
                ),
            )

            check(
                "Session renamed",
                renamed.title == "Renamed Session",
            )

            with SessionLocal() as independent_db:
                persisted = independent_db.get(
                    ChatSession, first.id
                )

                check(
                    "Rename committed",
                    persisted.title == "Renamed Session",
                )

            expect_error(
                "Unauthorized rename blocked",
                ChatSessionNotFoundError,
                lambda: service.rename_session(
                    db,
                    outsider_id,
                    first.id,
                    ChatSessionUpdate(title="Forbidden"),
                ),
            )

            # ----------------------------------------
            # MESSAGE HISTORY: 4
            # ----------------------------------------

            history = service.get_message_history(
                db, owner_id, first.id, pagination
            )

            check(
                "Empty message history",
                history.items == []
                and history.total == 0,
            )

            history = service.get_message_history(
                db,
                owner_id,
                first.id,
                ChatPaginationParams(
                    limit=5, offset=10
                ),
            )

            check(
                "History pagination metadata",
                history.limit == 5
                and history.offset == 10,
            )

            expect_error(
                "Unauthorized history blocked",
                ChatSessionNotFoundError,
                lambda: service.get_message_history(
                    db,
                    outsider_id,
                    first.id,
                    pagination,
                ),
            )

            expect_error(
                "Missing session history blocked",
                ChatSessionNotFoundError,
                lambda: service.get_message_history(
                    db,
                    owner_id,
                    uuid4(),
                    pagination,
                ),
            )

            # ----------------------------------------
            # SESSION DELETION: 3
            # ----------------------------------------

            expect_error(
                "Unauthorized deletion blocked",
                ChatSessionNotFoundError,
                lambda: service.delete_session(
                    db, outsider_id, first.id
                ),
            )

            service.delete_session(
                db, owner_id, first.id
            )

            with SessionLocal() as independent_db:
                check(
                    "Session deletion committed",
                    independent_db.get(
                        ChatSession, first.id
                    ) is None,
                )

            remaining = service.list_sessions(
                db, owner_id, pagination
            )

            check(
                "Remaining session preserved",
                remaining.total == 1
                and remaining.items[0].id == second.id,
            )

    finally:
        # Delete only fixtures created by this test.

        with SessionLocal() as cleanup_db:

            cleanup_db.execute(
                delete(ChatSession).where(
                    ChatSession.user_id.in_(test_user_ids)
                )
            )

            cleanup_db.execute(
                delete(Document).where(
                    Document.id.in_(test_document_ids),
                    Document.user_id == owner_id,
                )
            )

            cleanup_db.execute(
                delete(User).where(
                    User.id.in_(test_user_ids)
                )
            )

            cleanup_db.commit()

        print("Temporary fixtures cleaned up")

        with SessionLocal() as db:
            check(
                "Database record counts restored",
                get_counts(db) == baseline,
            )

    assert passed == 30, f"Unexpected count: {passed}"

    print(f"\nTests passed: {passed}/30")
    print("Final result: PASSED")


if __name__ == "__main__":
    run_tests()
