
from copy import deepcopy
from uuid import uuid4

from sqlalchemy import select, func
from pydantic import ValidationError

from app.database import SessionLocal
from app.models import User, Document, ChatSession, ChatMessage

from app.repositories import chat_session as sessions
from app.repositories import chat_message as messages

from app.schemas.rag_metadata import RAGMetadata
from app.generation.constants import CANONICAL_ABSTENTION


def build_metadata(document_id):

    return RAGMetadata.model_validate({
        "schema_version": 1,
        "status": "insufficient_context",
        "generation_status": "insufficient_context",
        "sources": [],
        "source_count": 0,
        "provider": None,
        "model": None,
        "finish_reason": None,
        "usage": {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
        },
        "total_usage": {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
            "usage_complete": True,
        },
        "retrieval": {
            "method": "hybrid",
            "requested_top_k": 3,
            "retrieved_chunk_count": 0,
            "document_id": document_id,
        },
        "verification": {
            "execution_status": "completed",
            "decision": "abstained",
            "verification_passed": False,
            "answer_release_allowed": False,
            "is_abstention": True,
            "reasons": ["insufficient_context"],
            "grounding_coverage": 0.0,
            "grounding_attempted": False,
            "grounding_completed": False,
            "blocked_claim_count": 0,
            "claim_count": None,
            "status_counts": None,
            "verification_method": None,
            "llm_request_count": 0,
            "failure_code": None,
            "failure_stage": None,
            "latency_seconds": 0.0,
        },
        "latency": {
            "retrieval_seconds": 0.1,
            "generation_seconds": 0.0,
            "verification_seconds": 0.0,
            "total_seconds": 0.1,
        },
    })


def get_counts(db):

    return {
        model.__tablename__: db.scalar(
            select(func.count()).select_from(model)
        )
        for model in (
            User,
            Document,
            ChatSession,
            ChatMessage,
        )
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

            session = sessions.create_chat_session(
                db, owner_id, document_id
            )

            session_id = session.id
            initial_activity = session.updated_at

            metadata = build_metadata(document_id)

            # EMPTY SESSION

            check(
                "Empty message history",
                messages.list_chat_messages(
                    db, session_id, owner_id
                ) == [],
            )

            check(
                "Initial message count",
                messages.count_chat_messages(
                    db, session_id, owner_id
                ) == 0,
            )

            check(
                "Initial sequence number",
                messages.get_next_sequence_number(
                    db, session_id, owner_id
                ) == 1,
            )

            # FIRST MESSAGE PAIR

            user_message, assistant_message = (
                messages.create_chat_message_pair(
                    db,
                    session_id,
                    owner_id,
                    "What is PostgreSQL?",
                    CANONICAL_ABSTENTION,
                    metadata,
                )
            )

            user_message_id = user_message.id
            assistant_message_id = assistant_message.id

            check(
                "Distinct message IDs",
                user_message_id != assistant_message_id,
            )

            check(
                "Correct message roles",
                user_message.role == "user"
                and assistant_message.role == "assistant",
            )

            check(
                "Correct session association",
                user_message.session_id == session_id
                and assistant_message.session_id == session_id,
            )

            check(
                "First pair sequence numbers",
                user_message.sequence_number == 1
                and assistant_message.sequence_number == 2,
            )

            check(
                "User metadata is null",
                user_message.rag_metadata is None,
            )

            check(
                "Assistant metadata stored",
                assistant_message.rag_metadata
                == metadata.model_dump(mode="json"),
            )

            check(
                "Safe fallback content preserved",
                assistant_message.content == CANONICAL_ABSTENTION,
            )

            check(
                "Question preserved",
                user_message.content == "What is PostgreSQL?",
            )

            check(
                "Session activity advanced",
                session.updated_at > initial_activity,
            )

            # SECOND MESSAGE PAIR

            second_user, second_assistant = (
                messages.create_chat_message_pair(
                    db,
                    session_id,
                    owner_id,
                    "What are transactions?",
                    CANONICAL_ABSTENTION,
                    metadata,
                )
            )

            check(
                "Second pair sequence numbers",
                second_user.sequence_number == 3
                and second_assistant.sequence_number == 4,
            )

            check(
                "Next sequence number",
                messages.get_next_sequence_number(
                    db, session_id, owner_id
                ) == 5,
            )

            check(
                "Message count after two pairs",
                messages.count_chat_messages(
                    db, session_id, owner_id
                ) == 4,
            )

            # DATABASE ROUND TRIP

            db.expire_all()

            stored = messages.get_chat_message(
                db,
                assistant_message_id,
                session_id,
                owner_id,
            )

            check(
                "Metadata database round trip",
                RAGMetadata.model_validate(
                    stored.rag_metadata
                ) == metadata,
            )

            check(
                "Owner message lookup",
                messages.get_chat_message(
                    db,
                    user_message_id,
                    session_id,
                    owner_id,
                ) is not None,
            )

            # HISTORY AND PAGINATION

            history = messages.list_chat_messages(
                db, session_id, owner_id
            )

            check(
                "Complete message history",
                len(history) == 4,
            )

            check(
                "Chronological sequence ordering",
                [m.sequence_number for m in history]
                == [1, 2, 3, 4],
            )

            check(
                "Pagination first page",
                [
                    m.sequence_number
                    for m in messages.list_chat_messages(
                        db, session_id, owner_id,
                        limit=2, offset=0,
                    )
                ] == [1, 2],
            )

            check(
                "Pagination second page",
                [
                    m.sequence_number
                    for m in messages.list_chat_messages(
                        db, session_id, owner_id,
                        limit=2, offset=2,
                    )
                ] == [3, 4],
            )

            check(
                "Offset beyond total",
                messages.list_chat_messages(
                    db, session_id, owner_id,
                    offset=100,
                ) == [],
            )

            # OWNERSHIP

            check(
                "Unauthorized message lookup blocked",
                messages.get_chat_message(
                    db,
                    user_message_id,
                    session_id,
                    outsider_id,
                ) is None,
            )

            check(
                "Unauthorized history blocked",
                messages.list_chat_messages(
                    db, session_id, outsider_id
                ) == [],
            )

            check(
                "Unauthorized count blocked",
                messages.count_chat_messages(
                    db, session_id, outsider_id
                ) == 0,
            )

            check(
                "Unauthorized sequence allocation blocked",
                messages.get_next_sequence_number(
                    db, session_id, outsider_id
                ) is None,
            )

            check(
                "Unauthorized insertion blocked",
                messages.create_chat_message_pair(
                    db,
                    session_id,
                    outsider_id,
                    "Unauthorized question",
                    CANONICAL_ABSTENTION,
                    metadata,
                ) is None,
            )

            # SESSION ISOLATION

            other_session = sessions.create_chat_session(
                db, owner_id, document_id
            )

            other_session_id = other_session.id

            check(
                "Cross-session lookup blocked",
                messages.get_chat_message(
                    db,
                    user_message_id,
                    other_session_id,
                    owner_id,
                ) is None,
            )

            check(
                "Independent session sequence",
                messages.get_next_sequence_number(
                    db, other_session_id, owner_id
                ) == 1,
            )

            check(
                "Missing session insertion blocked",
                messages.create_chat_message_pair(
                    db,
                    uuid4(),
                    owner_id,
                    "Missing session",
                    CANONICAL_ABSTENTION,
                    metadata,
                ) is None,
            )

            # DOCUMENT SCOPE VALIDATION

            wrong_metadata = build_metadata(uuid4())

            try:
                messages.create_chat_message_pair(
                    db,
                    session_id,
                    owner_id,
                    "Wrong document",
                    CANONICAL_ABSTENTION,
                    wrong_metadata,
                )
            except ValueError as error:
                check(
                    "Metadata document mismatch rejected",
                    str(error) == "RAG metadata document scope mismatch",
                )
            else:
                raise AssertionError(
                    "Document mismatch was accepted"
                )

            # ATOMIC PAIR ROLLBACK

            activity_before_failure = (
                sessions.get_chat_session(
                    db, session_id, owner_id
                ).updated_at
            )

            try:
                messages.create_chat_message_pair(
                    db,
                    session_id,
                    owner_id,
                    "Invalid response test",
                    "An unverified fabricated answer.",
                    metadata,
                )
            except ValidationError:
                check("Unsafe answer rejected", True)
            else:
                raise AssertionError(
                    "Unsafe answer was accepted"
                )

            check(
                "Failed pair leaves no partial messages",
                messages.count_chat_messages(
                    db, session_id, owner_id
                ) == 4,
            )

            check(
                "Failed pair preserves next sequence",
                messages.get_next_sequence_number(
                    db, session_id, owner_id
                ) == 5,
            )

            check(
                "Failed pair preserves session activity",
                sessions.get_chat_session(
                    db, session_id, owner_id
                ).updated_at == activity_before_failure,
            )

            # RECOVERY AFTER FAILED INSERTION

            recovered_user, recovered_assistant = (
                messages.create_chat_message_pair(
                    db,
                    session_id,
                    owner_id,
                    "Recovery test",
                    CANONICAL_ABSTENTION,
                    metadata,
                )
            )

            check(
                "Transaction remains usable",
                recovered_user.sequence_number == 5
                and recovered_assistant.sequence_number == 6,
            )

            check(
                "Final message count",
                messages.count_chat_messages(
                    db, session_id, owner_id
                ) == 6,
            )

            # CASCADE DELETION

            check(
                "Session deletion",
                sessions.delete_chat_session(
                    db, session_id, owner_id
                ) is True,
            )

            remaining_messages = db.scalar(
                select(func.count())
                .select_from(ChatMessage)
                .where(ChatMessage.session_id == session_id)
            )

            check(
                "Session deletion cascades to messages",
                remaining_messages == 0,
            )

        finally:
            db.rollback()
            print("Transaction rolled back")

    with SessionLocal() as db:
        check(
            "Database record counts restored",
            get_counts(db) == baseline,
        )

    assert passed == 40, passed

    print(f"\nTests passed: {passed}/40")
    print("Final result: PASSED")


if __name__ == "__main__":
    run_tests()
