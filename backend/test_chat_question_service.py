from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from sqlalchemy.exc import SQLAlchemyError

from app.generation.constants import CANONICAL_ABSTENTION
from app.schemas.chat_message import ChatMessageCreate
from app.services import chat_service
from app.services.exceptions import ChatPersistenceError, RAGExecutionError
from test_chat_message_repository import build_metadata


@pytest.fixture
def submission(monkeypatch):
    db = MagicMock()
    user_id, session_id, document_id = uuid4(), uuid4(), uuid4()
    payload = ChatMessageCreate(question="What does the document say?")
    metadata = build_metadata(document_id).model_dump(mode="json")
    metadata.pop("schema_version")
    expected_result = {
        **metadata,
        "question": payload.question,
        "answer": CANONICAL_ABSTENTION,
    }
    pipeline = MagicMock(return_value=expected_result)
    now = datetime.now(timezone.utc)
    common = {"session_id": session_id, "created_at": now}
    pair = MagicMock(return_value=(
        SimpleNamespace(**common, id=uuid4(), sequence_number=1, role="user",
                        content=payload.question, rag_metadata=None),
        SimpleNamespace(**common, id=uuid4(), sequence_number=2, role="assistant",
                        content=CANONICAL_ABSTENTION, rag_metadata=metadata),
    ))
    ownership = MagicMock(return_value=SimpleNamespace(document_id=document_id))
    monkeypatch.setattr(chat_service, "_require_active_user", MagicMock())
    monkeypatch.setattr(chat_service, "_require_ready_document", MagicMock())
    monkeypatch.setattr(chat_service, "_require_owned_session", ownership)
    monkeypatch.setattr(chat_service, "run_rag_pipeline", pipeline)
    monkeypatch.setattr(chat_service.message_repo, "create_chat_message_pair", pair)
    return SimpleNamespace(
        db=db, pipeline=pipeline, pair=pair, ownership=ownership,
        ask=lambda: chat_service.ask_question(db, user_id, session_id, payload),
    )


def test_submission_commits_validated_pair(submission):
    response = submission.ask()
    assert response.assistant_message.content == CANONICAL_ABSTENTION
    assert submission.ownership.call_args.kwargs == {"lock": True}
    submission.pair.assert_called_once()
    submission.db.commit.assert_called_once()


def test_submission_does_not_write_inconsistent_pipeline_output(submission):
    submission.pipeline.return_value["answer"] = "Unsupported output"
    with pytest.raises(RAGExecutionError):
        submission.ask()
    submission.pair.assert_not_called()
    submission.db.commit.assert_not_called()


def test_submission_rolls_back_when_commit_fails(submission):
    submission.db.commit.side_effect = SQLAlchemyError("private detail")
    with pytest.raises(ChatPersistenceError, match="Unable to save"):
        submission.ask()
    assert submission.db.rollback.call_count == 3
