
from copy import deepcopy
from datetime import datetime, timezone
from time import perf_counter
from uuid import uuid4

from pydantic import ValidationError

from app.generation.constants import CANONICAL_ABSTENTION
from app.generation.verification_decision import (
    VERIFICATION_FAILURE_RESPONSE,
    build_decision,
)
from app.generation.verification_service import (
    build_verification_result,
)
from app.rag.pipeline import (
    build_release_guard_failure,
    build_verification_summary,
    resolve_pipeline_status,
)
from app.schemas.rag_metadata import RAGMetadata
from app.schemas.chat_message import ChatMessageResponse


DOCUMENT_ID = uuid4()
SESSION_ID = uuid4()

passed = 0


def check(name, condition):
    global passed

    if not condition:
        raise AssertionError(name)

    passed += 1
    print(f"[PASS] {name}")


def expect_invalid(name, operation):
    try:
        operation()
    except ValidationError:
        check(name, True)
    else:
        raise AssertionError(
            f"{name}: expected ValidationError"
        )


def build_metadata(
    verification_result,
    generation_status="generated",
):
    summary = build_verification_summary(
        verification_result
    )

    return {
        "schema_version": 1,
        "status": resolve_pipeline_status(
            verification_result
        ),
        "generation_status": generation_status,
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
            "document_id": DOCUMENT_ID,
        },
        "verification": summary,
        "latency": {
            "retrieval_seconds": 0.0,
            "generation_seconds": 0.0,
            "verification_seconds": summary[
                "latency_seconds"
            ],
            "total_seconds": summary[
                "latency_seconds"
            ],
        },
    }


def build_message(metadata, content):
    return {
        "id": uuid4(),
        "session_id": SESSION_ID,
        "sequence_number": 2,
        "role": "assistant",
        "content": content,
        "rag_metadata": metadata,
        "created_at": datetime.now(timezone.utc),
    }


# ==========================================================
# TEST 1: CANONICAL ABSTENTION
# ==========================================================

print("\n=== CANONICAL ABSTENTION ===")

abstained = build_verification_result(
    decision_result=build_decision(
        decision="abstained",
        answer="Original answer",
        reasons=["insufficient_context"],
    ),
    execution_status="completed",
    start_time=perf_counter(),
)

abstained_metadata = build_metadata(
    abstained,
    generation_status="insufficient_context",
)

metadata = RAGMetadata.model_validate(
    abstained_metadata
)

check(
    "Abstention status",
    metadata.status == "insufficient_context",
)

check(
    "Abstention allows unknown coverage",
    metadata.verification.grounding_coverage is None,
)

message = ChatMessageResponse.model_validate(
    build_message(
        abstained_metadata,
        abstained["final_answer"],
    )
)

check(
    "Canonical abstention accepted",
    message.content == CANONICAL_ABSTENTION,
)

expect_invalid(
    "Abstention rejects verification failure text",
    lambda: ChatMessageResponse.model_validate(
        build_message(
            abstained_metadata,
            VERIFICATION_FAILURE_RESPONSE,
        )
    ),
)


# ==========================================================
# TEST 2: VERIFICATION REJECTION
# ==========================================================

print("\n=== VERIFICATION REJECTION ===")

rejected = build_verification_result(
    decision_result=build_decision(
        decision="rejected",
        answer="Unsupported generated answer",
        reasons=["citation_validation_failed"],
    ),
    execution_status="completed",
    start_time=perf_counter(),
)

rejected_metadata = build_metadata(rejected)

metadata = RAGMetadata.model_validate(
    rejected_metadata
)

check(
    "Rejection status",
    metadata.status == "verification_rejected",
)

check(
    "Rejection allows unknown coverage",
    metadata.verification.grounding_coverage is None,
)

message = ChatMessageResponse.model_validate(
    build_message(
        rejected_metadata,
        rejected["final_answer"],
    )
)

check(
    "Rejection fallback accepted",
    message.content == VERIFICATION_FAILURE_RESPONSE,
)

expect_invalid(
    "Rejected original answer blocked",
    lambda: ChatMessageResponse.model_validate(
        build_message(
            rejected_metadata,
            "Unsupported generated answer",
        )
    ),
)

expect_invalid(
    "Rejection rejects canonical abstention",
    lambda: ChatMessageResponse.model_validate(
        build_message(
            rejected_metadata,
            CANONICAL_ABSTENTION,
        )
    ),
)


# ==========================================================
# TEST 3: VERIFICATION EXECUTION FAILURE
# ==========================================================

print("\n=== VERIFICATION EXECUTION FAILURE ===")

failed = build_verification_result(
    decision_result=build_decision(
        decision="rejected",
        answer="",
        reasons=["verification_provider_timeout"],
    ),
    execution_status="failed",
    start_time=perf_counter(),
    grounding_attempted=True,
    failure_code="verification_provider_timeout",
    failure_stage="hybrid_grounding",
)

failed_metadata = build_metadata(failed)

metadata = RAGMetadata.model_validate(
    failed_metadata
)

check(
    "Execution failure status",
    metadata.status == "verification_failed",
)

check(
    "Failure allows unknown coverage",
    metadata.verification.grounding_coverage is None,
)

message = ChatMessageResponse.model_validate(
    build_message(
        failed_metadata,
        failed["final_answer"],
    )
)

check(
    "Execution failure fallback accepted",
    message.content == VERIFICATION_FAILURE_RESPONSE,
)

expect_invalid(
    "Execution failure rejects unsafe answer",
    lambda: ChatMessageResponse.model_validate(
        build_message(
            failed_metadata,
            "Unverified factual answer",
        )
    ),
)

expect_invalid(
    "Execution failure rejects canonical abstention",
    lambda: ChatMessageResponse.model_validate(
        build_message(
            failed_metadata,
            CANONICAL_ABSTENTION,
        )
    ),
)


# ==========================================================
# TEST 4: PIPELINE RELEASE GUARD FAILURE
# ==========================================================

print("\n=== RELEASE GUARD FAILURE ===")

guard_failure = build_release_guard_failure()
guard_metadata = build_metadata(guard_failure)

metadata = RAGMetadata.model_validate(
    guard_metadata
)

check(
    "Release guard failure status",
    metadata.status == "verification_failed",
)

check(
    "Release guard failure stage preserved",
    metadata.verification.failure_stage
    == "pipeline_release_guard",
)

check(
    "Release guard unknown coverage preserved",
    metadata.verification.grounding_coverage is None,
)

message = ChatMessageResponse.model_validate(
    build_message(
        guard_metadata,
        guard_failure["final_answer"],
    )
)

check(
    "Release guard fallback accepted",
    message.content == VERIFICATION_FAILURE_RESPONSE,
)


# ==========================================================
# TEST 5: COVERAGE VALIDATION
# ==========================================================

print("\n=== COVERAGE VALIDATION ===")

for coverage in (0.0, 0.5, 1.0, None):

    candidate = deepcopy(rejected_metadata)

    candidate["verification"][
        "grounding_coverage"
    ] = coverage

    metadata = RAGMetadata.model_validate(
        candidate
    )

    check(
        f"Valid coverage preserved: {coverage}",
        metadata.verification.grounding_coverage
        == coverage,
    )


for coverage in (
    -0.1,
    1.1,
    "0.5",
    True,
    float("nan"),
    float("inf"),
):

    candidate = deepcopy(rejected_metadata)

    candidate["verification"][
        "grounding_coverage"
    ] = coverage

    expect_invalid(
        f"Invalid coverage rejected: {coverage}",
        lambda: RAGMetadata.model_validate(candidate),
    )


# ==========================================================
# TEST 6: ACCEPTED VERIFICATION STRICTNESS
# ==========================================================

print("\n=== ACCEPTED VERIFICATION STRICTNESS ===")

accepted_metadata = deepcopy(rejected_metadata)

accepted_metadata.update({
    "status": "verified",
    "generation_status": "generated",
    "finish_reason": "stop",
    "sources": [{
        "source_id": "S1",
        "document_id": DOCUMENT_ID,
        "chunk_id": uuid4(),
        "chunk_index": 0,
        "page_number": 1,
        "page_end": 1,
        "content": "PostgreSQL supports transactions.",
    }],
    "source_count": 1,
})

accepted_metadata["retrieval"][
    "retrieved_chunk_count"
] = 1

accepted_metadata["verification"].update({
    "execution_status": "completed",
    "decision": "accepted",
    "verification_passed": True,
    "answer_release_allowed": True,
    "is_abstention": False,
    "reasons": [
        "all_verification_requirements_satisfied"
    ],
    "grounding_coverage": 1.0,
    "grounding_attempted": True,
    "grounding_completed": True,
    "blocked_claim_count": 0,
})

metadata = RAGMetadata.model_validate(
    accepted_metadata
)

check(
    "Accepted full grounding coverage",
    metadata.verification.grounding_coverage == 1.0,
)

for coverage in (None, 0.0, 0.5, 0.99):

    candidate = deepcopy(accepted_metadata)

    candidate["verification"][
        "grounding_coverage"
    ] = coverage

    expect_invalid(
        f"Accepted incomplete coverage blocked: {coverage}",
        lambda: RAGMetadata.model_validate(candidate),
    )

message = ChatMessageResponse.model_validate(
    build_message(
        accepted_metadata,
        "PostgreSQL supports transactions. [S1]",
    )
)

check(
    "Verified assistant response accepted",
    message.rag_metadata.status == "verified",
)


# ==========================================================
# TEST 7: JSON SERIALIZATION
# ==========================================================

print("\n=== JSON SERIALIZATION ===")

for payload in (
    abstained_metadata,
    rejected_metadata,
    failed_metadata,
    guard_metadata,
    accepted_metadata,
):

    original = RAGMetadata.model_validate(payload)

    restored = RAGMetadata.model_validate_json(
        original.model_dump_json()
    )

    check(
        f"JSON round trip: {original.status}",
        original == restored,
    )


# ==========================================================
# FINAL RESULT
# ==========================================================

EXPECTED_CHECKS = 39

assert passed == EXPECTED_CHECKS, (
    f"Expected {EXPECTED_CHECKS}, got {passed}"
)

print(f"\nTests passed: {passed}/{EXPECTED_CHECKS}")
print("Database operations: 0")
print("External API requests: 0")
print("Final result: PASSED")
