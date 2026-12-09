
from copy import deepcopy
from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

from pydantic import ValidationError

from app.generation.constants import CANONICAL_ABSTENTION
from app.schemas.chat_message import (
    ChatMessageResponse,
    ChatMessagePairResponse,
    ChatMessageListResponse,
)


passed = 0


def test(name, schema, data, valid=True):
    global passed

    try:
        schema.model_validate(data)
        accepted = True
    except ValidationError:
        accepted = False

    assert accepted == valid, name

    passed += 1
    print("[PASS]", name)


session_id = uuid4()
document_id = uuid4()
timestamp = datetime.now(timezone.utc)

usage = dict(
    prompt_tokens=0,
    completion_tokens=0,
    total_tokens=0,
)

metadata = dict(
    schema_version=1,
    status="insufficient_context",
    generation_status="insufficient_context",
    sources=[],
    source_count=0,
    provider=None,
    model=None,
    finish_reason=None,
    usage=usage,
    total_usage={
        **usage,
        "usage_complete": True,
    },
    retrieval=dict(
        method="hybrid",
        requested_top_k=3,
        retrieved_chunk_count=0,
        document_id=document_id,
    ),
    verification=dict(
        execution_status="completed",
        decision="abstained",
        verification_passed=False,
        answer_release_allowed=False,
        is_abstention=True,
        reasons=["insufficient_context"],
        grounding_coverage=0.0,
        grounding_attempted=False,
        grounding_completed=False,
        blocked_claim_count=0,
        claim_count=None,
        status_counts=None,
        verification_method=None,
        llm_request_count=0,
        failure_code=None,
        failure_stage=None,
        latency_seconds=0.0,
    ),
    latency=dict(
        retrieval_seconds=0.1,
        generation_seconds=0.0,
        verification_seconds=0.0,
        total_seconds=0.1,
    ),
)

user = dict(
    id=uuid4(),
    session_id=session_id,
    sequence_number=1,
    role="user",
    content="What is PostgreSQL?",
    rag_metadata=None,
    created_at=timestamp,
)

assistant = dict(
    id=uuid4(),
    session_id=session_id,
    sequence_number=2,
    role="assistant",
    content=CANONICAL_ABSTENTION,
    rag_metadata=metadata,
    created_at=timestamp,
)


# MESSAGE RESPONSE

test("User message", ChatMessageResponse, user)
test("Assistant message", ChatMessageResponse, assistant)

test(
    "Attribute-based response",
    ChatMessageResponse,
    SimpleNamespace(**assistant),
)

for field, value in [
    ("role", "system"),
    ("content", ""),
    ("content", "   "),
    ("sequence_number", 0),
    ("sequence_number", True),
    ("sequence_number", "1"),
    ("created_at", datetime.now()),
    ("rag_metadata", metadata),
]:
    test(
        f"Invalid user {field}",
        ChatMessageResponse,
        {**user, field: value},
        False,
    )

test(
    "Assistant without metadata",
    ChatMessageResponse,
    {**assistant, "rag_metadata": None},
    False,
)

test(
    "Unsafe fallback content",
    ChatMessageResponse,
    {**assistant, "content": "Unverified answer"},
    False,
)


# MESSAGE PAIR

pair = dict(
    user_message=user,
    assistant_message=assistant,
)

test("Valid message pair", ChatMessagePairResponse, pair)

test(
    "Reversed message roles",
    ChatMessagePairResponse,
    dict(user_message=assistant, assistant_message=user),
    False,
)

for field, value in [
    ("id", user["id"]),
    ("session_id", uuid4()),
    ("sequence_number", 3),
    ("sequence_number", 1),
]:
    test(
        f"Invalid pair {field}",
        ChatMessagePairResponse,
        {
            **pair,
            "assistant_message": {
                **assistant,
                field: value,
            },
        },
        False,
    )


# CONVERSATION HISTORY

history = dict(
    items=[user, assistant],
    total=2,
    limit=20,
    offset=0,
)

test("Valid history", ChatMessageListResponse, history)

test(
    "Empty history",
    ChatMessageListResponse,
    {**history, "items": [], "total": 0},
)

test(
    "Offset beyond total",
    ChatMessageListResponse,
    {**history, "items": [], "offset": 10},
)

test(
    "Single message page",
    ChatMessageListResponse,
    {**history, "items": [assistant], "offset": 1},
)

for field, value in [
    ("limit", 1),
    ("total", 1),
    ("offset", 1),
    ("offset", -1),
    ("items", [assistant, user]),
    ("items", [user, user]),
    ("items", [
        user,
        {**assistant, "session_id": uuid4()},
    ]),
]:
    test(
        f"Invalid history {field}",
        ChatMessageListResponse,
        {**history, field: value},
        False,
    )


# SERIALIZATION

response = ChatMessagePairResponse.model_validate(pair)

assert ChatMessagePairResponse.model_validate_json(
    response.model_dump_json()
) == response

passed += 1
print("[PASS] JSON round trip")

assert passed == 31, passed

print(f"\nTests passed: {passed}/31")
print("Final result: PASSED")
