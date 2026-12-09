from copy import deepcopy

from app.generation.constants import (
    CANONICAL_ABSTENTION
)

from app.generation.verification_decision import (
    VERIFICATION_FAILURE_RESPONSE,
    evaluate_verification_decision
)

from time import perf_counter

from sqlalchemy.orm import Session

from app.retrieval.hybrid_search import (
    hybrid_search
)

from app.generation.answer_generator import (
    generate_answer
)

from app.generation.verification_service import (
    verify_generated_answer
)

from app.generation.citation_validator import (
    extract_citations
)

DEFAULT_TOP_K = 3

TOKEN_USAGE_KEYS = (
    "prompt_tokens",
    "completion_tokens",
    "total_tokens"
)

# ==========================================================
# FINAL PIPELINE STATUS
# ==========================================================

def resolve_pipeline_status(
    verification_result: dict
) -> str:
    """
    Resolve the final pipeline status from the
    verification service outcome.
    """

    if verification_result["execution_status"] == "failed":

        return "verification_failed"

    decision = verification_result["decision"]

    if decision == "accepted":

        return "verified"

    if decision == "abstained":

        return "insufficient_context"

    if decision == "rejected":

        return "verification_rejected"

    raise ValueError(
        f"Unknown verification decision: {decision}"
    )


# ==========================================================
# INDEPENDENT ANSWER RELEASE GUARD
# ==========================================================


def build_release_guard_failure() -> dict:
    """
    Return a controlled failure when the verification
    service produces an inconsistent result.
    """

    return {
        "execution_status": "failed",
        "decision": "rejected",
        "verification_passed": False,
        "answer_release_allowed": False,
        "is_abstention": False,
        "final_answer": VERIFICATION_FAILURE_RESPONSE,
        "reasons": [
            "inconsistent_verification_result"
        ],
        "blocked_claims": [],
        "grounding_coverage": None,
        "grounding_attempted": True,
        "grounding_completed": False,
        "grounding_report": None,
        "failure_code": (
            "inconsistent_verification_result"
        ),
        "failure_stage": "pipeline_release_guard",
        "latency_seconds": 0.0
    }


def enforce_release_policy(
    generation_result: dict,
    verification_result: dict
) -> dict:
    """
    Independently enforce the pipeline's final
    answer release policy.

    Reject inconsistent verification results.
    Never release an answer merely because it
    appears in the final_answer field.
    """

    if not isinstance(verification_result, dict):

        return build_release_guard_failure()

    execution_status = verification_result.get(
        "execution_status"
    )

    decision = verification_result.get(
        "decision"
    )

    release_allowed = verification_result.get(
        "answer_release_allowed"
    )

    verification_passed = verification_result.get(
        "verification_passed"
    )

    is_abstention = verification_result.get(
        "is_abstention"
    )

    final_answer = verification_result.get(
        "final_answer"
    )

    if execution_status not in {
        "completed",
        "failed"
    }:

        return build_release_guard_failure()

    if decision not in {
        "accepted",
        "abstained",
        "rejected"
    }:

        return build_release_guard_failure()

    # ======================================================
    # ACCEPTED ANSWER
    # ======================================================

    if decision == "accepted":

        if (
            execution_status != "completed"
            or release_allowed is not True
            or verification_passed is not True
            or is_abstention is not False
            or generation_result.get("status")
            != "generated"
            or generation_result.get("finish_reason")
            != "stop"
            or verification_result.get(
                "grounding_attempted"
            ) is not True
            or verification_result.get(
                "grounding_completed"
            ) is not True
            or type(
                verification_result.get(
                    "grounding_coverage"
                )
            ) is not float
            or verification_result.get(
                "grounding_coverage"
            ) != 1.0
            or not isinstance(final_answer, str)
            or not final_answer.strip()
            or final_answer
            != generation_result.get("answer")
            or verification_result.get(
                "failure_code"
            ) is not None
        ):

            return build_release_guard_failure()

        grounding_report = verification_result.get(
            "grounding_report"
        )

        if (
            not isinstance(grounding_report, dict)
            or grounding_report.get(
                "verification_status"
            ) != "completed"
            or grounding_report.get(
                "response_validation_passed"
            ) is not True
            or grounding_report.get(
                "all_applicable_claims_supported"
            ) is not True
        ):

            return build_release_guard_failure()

        cited_ids = set(
            extract_citations(final_answer)
        )

        available_ids = {
            source["source_id"]
            for source in generation_result["sources"]
        }


        if (
            not cited_ids
            or not cited_ids.issubset(available_ids)
        ):

            return build_release_guard_failure()

        # Independently revalidate the grounding report
        # against the original generation snapshot.

        try:

            revalidated_decision = (
                evaluate_verification_decision(
                    generation_result=generation_result,
                    grounding_result=grounding_report
                )
            )

        except Exception:

            return build_release_guard_failure()

        if (
            revalidated_decision["decision"]
            != "accepted"
            or revalidated_decision[
                "verification_passed"
            ] is not True
            or revalidated_decision[
                "answer_release_allowed"
            ] is not True
            or revalidated_decision["final_answer"]
            != final_answer
            or revalidated_decision[
                "grounding_coverage"
            ] != 1.0
            or revalidated_decision["blocked_claims"]
        ):

            return build_release_guard_failure()

        return verification_result


    # ======================================================
    # ABSTENTION
    # ======================================================


    if decision == "abstained":

        if (
            execution_status != "completed"
            or release_allowed is not False
            or verification_passed is not False
            or is_abstention is not True
            or generation_result.get("status")
            != "insufficient_context"
            or final_answer != CANONICAL_ABSTENTION
        ):

            return build_release_guard_failure()

        try:

            revalidated_decision = (
                evaluate_verification_decision(
                    generation_result=generation_result,
                    grounding_result=None
                )
            )

        except Exception:

            return build_release_guard_failure()

        if (
            revalidated_decision["decision"]
            != "abstained"
            or revalidated_decision["final_answer"]
            != CANONICAL_ABSTENTION
        ):

            return build_release_guard_failure()

        return verification_result


    # ======================================================
    # REJECTED ANSWER
    # ======================================================

    if (
        release_allowed is not False
        or verification_passed is not False
        or is_abstention is not False
        or final_answer != VERIFICATION_FAILURE_RESPONSE
    ):

        return build_release_guard_failure()

    return verification_result


# ==========================================================
# RELEASED SOURCE SELECTION
# ==========================================================

def select_released_sources(
    sources: list[dict],
    verification_result: dict
) -> list[dict]:
    """
    Release only sources cited by an accepted answer.

    Do not release retrieved sources for rejected
    answers or abstention responses.
    """

    if (
        verification_result["execution_status"]
        != "completed"
        or verification_result["decision"]
        != "accepted"
        or verification_result["answer_release_allowed"]
        is not True
    ):

        return []

    final_answer = verification_result["final_answer"]

    cited_ids = set(
        extract_citations(final_answer)
    )

    return [
        source
        for source in sources
        if source["source_id"] in cited_ids
    ]

# ==========================================================
# SAFE VERIFICATION SUMMARY
# ==========================================================

def build_verification_summary(
    verification_result: dict
) -> dict:
    """
    Expose selected verification metadata without
    releasing raw rejected claims or assessments.
    """

    grounding_report = (
        verification_result["grounding_report"]
    )

    return {
        "execution_status": (
            verification_result["execution_status"]
        ),
        "decision": (
            verification_result["decision"]
        ),
        "verification_passed": (
            verification_result["verification_passed"]
        ),
        "answer_release_allowed": (
            verification_result["answer_release_allowed"]
        ),
        "is_abstention": (
            verification_result["is_abstention"]
        ),
        "reasons": (
            verification_result["reasons"]
        ),
        "grounding_coverage": (
            verification_result["grounding_coverage"]
        ),
        "grounding_attempted": (
            verification_result["grounding_attempted"]
        ),
        "grounding_completed": (
            verification_result["grounding_completed"]
        ),
        "blocked_claim_count": len(
            verification_result["blocked_claims"]
        ),
        "claim_count": (
            grounding_report.get("claim_count")
            if grounding_report is not None
            else None
        ),
        "status_counts": (
            grounding_report.get("status_counts")
            if grounding_report is not None
            else None
        ),
        "verification_method": (
            grounding_report.get("verification_method")
            if grounding_report is not None
            else None
        ),
        "llm_request_count": (
            grounding_report.get("llm_request_count")
            if grounding_report is not None
            else (
                None
                if verification_result["grounding_attempted"]
                else 0
            )
        ),
        "failure_code": (
            verification_result["failure_code"]
        ),
        "failure_stage": (
            verification_result["failure_stage"]
        ),
        "latency_seconds": (
            verification_result["latency_seconds"]
        )
    }

# ==========================================================
# COMBINED TOKEN USAGE
# ==========================================================

def calculate_total_usage(
    generation_result: dict,
    verification_result: dict
) -> dict:
    """
    Combine generation and grounding token usage.

    Return unknown totals when usage information
    is incomplete instead of underreporting usage.
    """

    unknown_usage = {
        key: None
        for key in TOKEN_USAGE_KEYS
    }

    generation_usage = generation_result.get(
        "usage"
    )

    if not isinstance(generation_usage, dict):

        return {
            **unknown_usage,
            "usage_complete": False
        }

    grounding_report = verification_result[
        "grounding_report"
    ]

    if not verification_result["grounding_attempted"]:

        verification_usage = {
            key: 0
            for key in TOKEN_USAGE_KEYS
        }

    elif (
        grounding_report is None
        or grounding_report.get("usage_complete")
        is not True
    ):

        return {
            **unknown_usage,
            "usage_complete": False
        }

    else:

        verification_usage = grounding_report.get(
            "usage"
        )

    if not isinstance(verification_usage, dict):

        return {
            **unknown_usage,
            "usage_complete": False
        }

    combined_usage = {}

    for key in TOKEN_USAGE_KEYS:

        generation_value = generation_usage.get(
            key
        )

        verification_value = verification_usage.get(
            key
        )

        if (
            type(generation_value) is not int
            or generation_value < 0
            or type(verification_value) is not int
            or verification_value < 0
        ):

            return {
                **unknown_usage,
                "usage_complete": False
            }

        combined_usage[key] = (
            generation_value
            + verification_value
        )

    for usage in (
        generation_usage,
        verification_usage
    ):

        if (
            usage["prompt_tokens"]
            + usage["completion_tokens"]
            != usage["total_tokens"]
        ):

            return {
                **unknown_usage,
                "usage_complete": False
            }

    return {
        **combined_usage,
        "usage_complete": True
    }

# ==========================================================
# VERIFIED RAG PIPELINE
# ==========================================================

def run_rag_pipeline(
    db: Session,
    question: str,
    document_id: str | None = None,
    top_k: int = DEFAULT_TOP_K,
    *,
    release_read_transaction: bool = False,
) -> dict:
    """
    Execute retrieval, generation, grounding
    verification and controlled answer release.

    Callers that own a read-only transaction can release its
    connection before provider requests.
    """

    pipeline_start = perf_counter()

    if not isinstance(question, str):

        raise TypeError(
            "Question must be a string."
        )

    if not question.strip():

        raise ValueError(
            "Question cannot be empty."
        )

    if type(top_k) is not int:

        raise TypeError(
            "Top K must be an integer."
        )

    if top_k <= 0:

        raise ValueError(
            "Top K must be greater than zero."
        )

    question = question.strip()

    # ======================================================
    # STAGE 1: HYBRID RETRIEVAL
    # ======================================================

    retrieval_start = perf_counter()

    retrieved_chunks = hybrid_search(
        db=db,
        question=question,
        document_id=document_id,
        top_k=top_k
    )
    if release_read_transaction:
        db.rollback()

    retrieval_latency = round(
        perf_counter() - retrieval_start,
        4
    )

    # ======================================================
    # STAGE 2: ANSWER GENERATION
    # ======================================================

    generation_start = perf_counter()

    generation_result = generate_answer(
        question=question,
        retrieved_chunks=retrieved_chunks
    )

    generation_latency = round(
        perf_counter() - generation_start,
        4
    )

    # ======================================================
    # STAGE 3: ANSWER VERIFICATION
    # ======================================================

    verification_start = perf_counter()

    generation_result = deepcopy(generation_result)

    verification_result = verify_generated_answer(
        generation_result=deepcopy(generation_result)
    )

    verification_result = enforce_release_policy(
        generation_result=generation_result,
        verification_result=verification_result
    )

    verification_result = {
        **verification_result,
        "latency_seconds": round(
            perf_counter() - verification_start,
            4
        )
    }

    # ======================================================
    # STAGE 4: CONTROLLED ANSWER RELEASE
    # ======================================================

    final_status = resolve_pipeline_status(
        verification_result
    )

    released_sources = select_released_sources(
        sources=generation_result["sources"],
        verification_result=verification_result
    )

    verification_summary = (
        build_verification_summary(
            verification_result
        )
    )

    total_usage = calculate_total_usage(
        generation_result,
        verification_result
    )

    # ======================================================
    # STAGE 5: FINAL PIPELINE RESPONSE
    # ======================================================

    return {
        "question": question,

        "answer": (
            verification_result["final_answer"]
        ),

        "status": final_status,

        "generation_status": (
            generation_result["status"]
        ),

        "sources": released_sources,

        "source_count": len(released_sources),

        "provider": (
            generation_result["provider"]
        ),

        "model": (
            generation_result["model"]
        ),

        "finish_reason": (
            generation_result["finish_reason"]
        ),

        "usage": generation_result.get("usage"),

        "total_usage": total_usage,

        "retrieval": {
            "method": "hybrid",
            "requested_top_k": top_k,
            "retrieved_chunk_count": len(
                retrieved_chunks
            ),
            "document_id": document_id
        },

        "verification": verification_summary,

        "latency": {
            "retrieval_seconds": (
                retrieval_latency
            ),
            "generation_seconds": (
                generation_latency
            ),
            "verification_seconds": (
                verification_result["latency_seconds"]
            ),
            "total_seconds": round(
                perf_counter() - pipeline_start,
                4
            )
        }
    }
