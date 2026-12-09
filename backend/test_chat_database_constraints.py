
from uuid import uuid4

from sqlalchemy import (
    select,
    func,
    delete,
    null,
    JSON,
)

from sqlalchemy.exc import IntegrityError

from app.database import SessionLocal

from app.models import (
    User,
    Document,
    DocumentChunk,
    ChatSession,
    ChatMessage,
    EvaluationResult,
)


EXPECTED_TEST_COUNT = 27

BASELINE_MODELS = (
    User,
    Document,
    DocumentChunk,
    ChatSession,
    ChatMessage,
    EvaluationResult,
)


def get_record_counts(db):

    return {
        model.__tablename__: db.scalar(
            select(func.count()).select_from(model)
        )
        for model in BASELINE_MODELS
    }


def run_tests():

    passed = []

    def check(name, condition):

        if not condition:
            raise AssertionError(name)

        passed.append(name)

        print(f"[PASS] {name}")


    def expect_integrity_error(
        db,
        name,
        operation,
        expected_sqlstate,
        expected_constraint=None,
        expected_column=None,
    ):

        try:

            with db.begin_nested():

                operation()

                db.flush()

        except IntegrityError as error:

            original = error.orig

            actual_sqlstate = getattr(
                original,
                "sqlstate",
                None,
            )

            diagnostics = getattr(
                original,
                "diag",
                None,
            )

            actual_constraint = getattr(
                diagnostics,
                "constraint_name",
                None,
            )

            actual_column = getattr(
                diagnostics,
                "column_name",
                None,
            )

            assert actual_sqlstate == expected_sqlstate, (
                f"{name}: expected SQLSTATE "
                f"{expected_sqlstate}, got {actual_sqlstate}"
            )

            if expected_constraint is not None:

                allowed_constraints = (
                    {expected_constraint}
                    if isinstance(expected_constraint, str)
                    else set(expected_constraint)
                )

                assert actual_constraint in allowed_constraints, (
                    f"{name}: expected one of "
                    f"{sorted(allowed_constraints)}, "
                    f"got {actual_constraint}"
                )

            if expected_column is not None:

                assert actual_column == expected_column, (
                    f"{name}: expected column "
                    f"{expected_column}, got {actual_column}"
                )

            check(
                f"{name} | "
                f"SQLSTATE={actual_sqlstate} | "
                f"Constraint={actual_constraint} | "
                f"Column={actual_column}",
                True,
            )

        else:

            raise AssertionError(
                f"{name}: invalid operation was accepted"
            )


    print("=" * 70)
    print("VERITYRAG - CHAT DATABASE CONSTRAINT TESTS")
    print("=" * 70)

    with SessionLocal() as db:

        baseline = get_record_counts(db)

        db.rollback()

        print("\nBASELINE RECORD COUNTS")

        for table, count in baseline.items():

            print(f"{table:25} {count}")

        try:

            # Use an existing valid user-document pair.
            # No new users or documents are required.

            document = db.scalars(
                select(Document)
                .join(
                    User,
                    Document.user_id == User.id,
                )
                .where(User.is_active.is_(True))
                .order_by(Document.id)
                .limit(1)
            ).first()

            if document is None:

                raise RuntimeError(
                    "No document owned by an active user."
                )

            user_id = document.user_id

            document_id = document.id


            def add_session(**overrides):

                values = {
                    "id": uuid4(),
                    "user_id": user_id,
                    "document_id": document_id,
                    "title": "Temporary constraint test",
                }

                values.update(overrides)

                session = ChatSession(**values)

                db.add(session)

                db.flush()

                return session


            print("\nVALID RECORD INSERTION")

            session = add_session()

            session_id = session.id

            check(
                "Valid chat session accepted",
                session_id is not None,
            )


            def add_message(**overrides):

                values = {
                    "id": uuid4(),
                    "session_id": session_id,
                    "sequence_number": 10,
                    "role": "user",
                    "content": "Temporary test message",
                    "rag_metadata": None,
                }

                values.update(overrides)

                message = ChatMessage(**values)

                db.add(message)

                db.flush()

                return message


            user_message = add_message(
                sequence_number=1,
            )

            check(
                "Valid user message accepted",
                user_message.id is not None,
            )

            assistant_message = add_message(
                sequence_number=2,
                role="assistant",
                content="Temporary assistant response",
                rag_metadata={
                    "schema_version": 1,
                    "status": "verified",
                },
            )

            check(
                "Valid assistant message accepted",
                assistant_message.id is not None,
            )

            db.expire(
                user_message,
                ["rag_metadata"],
            )

            db.expire(
                assistant_message,
                ["rag_metadata"],
            )

            check(
                "Metadata round trip preserves NULL and JSON",
                user_message.rag_metadata is None
                and assistant_message.rag_metadata == {
                    "schema_version": 1,
                    "status": "verified",
                },
            )


            print("\nSESSION CONSTRAINT ENFORCEMENT")

            expect_integrity_error(
                db,
                "Empty session title rejected",
                lambda: add_session(title=""),
                "23514",
                "ck_chat_sessions_title_nonempty",
            )

            expect_integrity_error(
                db,
                "Space-only session title rejected",
                lambda: add_session(title="   "),
                "23514",
                "ck_chat_sessions_title_nonempty",
            )

            expect_integrity_error(
                db,
                "Missing document identifier rejected",
                lambda: add_session(document_id=None),
                "23502",
                expected_column="document_id",
            )

            expect_integrity_error(
                db,
                "Nonexistent document rejected",
                lambda: add_session(document_id=uuid4()),
                "23503",
                "fk_chat_sessions_document_id",
            )


            print("\nMESSAGE CONSTRAINT ENFORCEMENT")

            expect_integrity_error(
                db,
                "Invalid message role rejected",
                lambda: add_message(role="system"),
                "23514",
                {
                    "ck_chat_messages_valid_role",
                    "ck_chat_messages_role_metadata",
                },
            )

            expect_integrity_error(
                db,
                "Zero sequence number rejected",
                lambda: add_message(sequence_number=0),
                "23514",
                "ck_chat_messages_positive_sequence",
            )

            expect_integrity_error(
                db,
                "Negative sequence number rejected",
                lambda: add_message(sequence_number=-1),
                "23514",
                "ck_chat_messages_positive_sequence",
            )

            expect_integrity_error(
                db,
                "Duplicate session sequence rejected",
                lambda: add_message(sequence_number=1),
                "23505",
                "uq_chat_messages_session_sequence",
            )

            expect_integrity_error(
                db,
                "Empty message content rejected",
                lambda: add_message(content=""),
                "23514",
                "ck_chat_messages_content_nonempty",
            )

            expect_integrity_error(
                db,
                "Space-only message content rejected",
                lambda: add_message(content="   "),
                "23514",
                "ck_chat_messages_content_nonempty",
            )

            expect_integrity_error(
                db,
                "User metadata object rejected",
                lambda: add_message(
                    rag_metadata={"status": "verified"}
                ),
                "23514",
                "ck_chat_messages_role_metadata",
            )

            expect_integrity_error(
                db,
                "Assistant SQL NULL metadata rejected",
                lambda: add_message(
                    role="assistant",
                    rag_metadata=null(),
                ),
                "23514",
                "ck_chat_messages_role_metadata",
            )

            expect_integrity_error(
                db,
                "Assistant JSON null metadata rejected",
                lambda: add_message(
                    role="assistant",
                    rag_metadata=JSON.NULL,
                ),
                "23514",
                "ck_chat_messages_role_metadata",
            )

            expect_integrity_error(
                db,
                "Assistant JSON array metadata rejected",
                lambda: add_message(
                    role="assistant",
                    rag_metadata=[],
                ),
                "23514",
                "ck_chat_messages_role_metadata",
            )

            expect_integrity_error(
                db,
                "Nonexistent session rejected",
                lambda: add_message(
                    session_id=uuid4()
                ),
                "23503",
                "chat_messages_session_id_fkey",
            )


            print("\nDELETION POLICY ENFORCEMENT")

            expect_integrity_error(
                db,
                "Referenced document deletion rejected",
                lambda: db.execute(
                    delete(Document).where(
                        Document.id == document_id
                    )
                ),
                "23503",
                "fk_chat_sessions_document_id",
            )

            db.execute(
                delete(ChatSession).where(
                    ChatSession.id == session_id
                )
            )

            db.flush()

            remaining_messages = db.scalar(
                select(func.count())
                .select_from(ChatMessage)
                .where(
                    ChatMessage.session_id == session_id
                )
            )

            check(
                "Session deletion cascades to messages",
                remaining_messages == 0,
            )

        finally:

            # Never commit temporary test data.
            db.rollback()

            print("\nOuter transaction rolled back.")


    print("\nFINAL ROLLBACK VERIFICATION")

    with SessionLocal() as db:

        final_counts = get_record_counts(db)

        for table, expected in baseline.items():

            actual = final_counts[table]

            check(
                f"{table} record count restored ({actual})",
                actual == expected,
            )

        db.rollback()


    print("\n" + "=" * 70)
    print("TEST SUMMARY")
    print("=" * 70)

    print(
        f"Tests passed: {len(passed)} / "
        f"{EXPECTED_TEST_COUNT}"
    )

    assert len(passed) == EXPECTED_TEST_COUNT

    print("Committed test records: 0")
    print("External API requests: 0")
    print("Final result: PASSED")


if __name__ == "__main__":

    run_tests()
