
import json

from time import perf_counter

from app.generation.deterministic_grounding import (
    partition_grounding_claims
)

from app.generation.grounding_verifier import (
    DEFAULT_BATCH_SIZE,
    MAX_BATCH_SIZE,
    MAX_CLAIMS,
    GroundingVerificationError,
    calculate_grounding_metrics,
    verify_claim_grounding
)

from app.generation.grounding_response_parser import (
    parse_grounding_response
)


def merge_grounding_assessments(
    claims: list[dict],
    deterministic_assessments: list[dict],
    semantic_assessments: list[dict]
) -> dict:
    """
    Merge deterministic and semantic assessments.

    Validate complete claim coverage, assessment
    structure, source identifiers and status consistency.

    Restore the original claim order.
    """

    combined_assessments = (
        deterministic_assessments
        + semantic_assessments
    )

    if not claims:

        if combined_assessments:

            raise GroundingVerificationError(
                "Assessments exist without claim candidates."
            )

        return {
            "assessments": [],
            "assessment_count": 0,
            "status_counts": {
                "supported": 0,
                "partially_supported": 0,
                "unsupported": 0,
                "contradicted": 0,
                "not_applicable": 0,
                "unverifiable": 0
            },
            "response_validation_passed": None
        }

    # Reuse the existing strict response parser
    # to validate the complete merged report.

    serialized_response = json.dumps(
        {
            "assessments": combined_assessments
        },
        ensure_ascii=False,
        allow_nan=False
    )

    validated_result = parse_grounding_response(
        response_text=serialized_response,
        claims=claims
    )

    return validated_result


def verify_hybrid_grounding(
    claims: list[dict],
    batch_size: int = DEFAULT_BATCH_SIZE
) -> dict:
    """
    Perform hybrid grounding verification.

    Recognize canonical abstentions deterministically.
    Verify remaining candidates using the LLM.

    Return one complete, validated grounding report.

    Never return a successful partial report when
    semantic verification fails.
    """

    start_time = perf_counter()

    # Validate global limits before partitioning.

    if not isinstance(claims, list):

        raise TypeError("Claims must be a list.")

    if type(batch_size) is not int:

        raise TypeError(
            "Batch size must be an integer."
        )

    if not 1 <= batch_size <= MAX_BATCH_SIZE:

        raise ValueError(
            f"Batch size must be between "
            f"1 and {MAX_BATCH_SIZE}."
        )

    if len(claims) > MAX_CLAIMS:

        raise ValueError(
            f"Claim count exceeds the maximum "
            f"of {MAX_CLAIMS}."
        )

    # Separate deterministic and semantic candidates.

    partition_result = partition_grounding_claims(
        claims
    )

    deterministic_assessments = partition_result[
        "deterministic_assessments"
    ]

    semantic_claims = partition_result[
        "semantic_claims"
    ]

    deterministic_count = partition_result[
        "deterministic_claim_count"
    ]

    semantic_count = partition_result[
        "semantic_claim_count"
    ]

    # Verify only candidates that require
    # semantic reasoning.
    #
    # The existing semantic verifier safely skips
    # external requests when the claim list is empty.

    semantic_result = verify_claim_grounding(
        claims=semantic_claims,
        batch_size=batch_size
    )

    # Reject incomplete semantic verification.

    if semantic_count > 0:

        if (
            semantic_result["verification_status"]
            != "completed"
        ):

            raise GroundingVerificationError(
                "Semantic verification did not complete."
            )

        if (
            semantic_result["response_validation_passed"]
            is not True
        ):

            raise GroundingVerificationError(
                "Semantic response validation failed."
            )

        if (
            semantic_result["semantic_verification_performed"]
            is not True
        ):

            raise GroundingVerificationError(
                "Semantic verification was not performed."
            )

    semantic_assessments = semantic_result[
        "assessments"
    ]

    expected_semantic_ids = [
        claim["claim_id"]
        for claim in semantic_claims
    ]

    actual_semantic_ids = [
        assessment["claim_id"]
        for assessment in semantic_assessments
    ]

    if actual_semantic_ids != expected_semantic_ids:

        raise GroundingVerificationError(
            "Semantic assessment coverage mismatch."
        )

    # Merge both assessment groups and validate
    # the complete result.

    merged_result = merge_grounding_assessments(
        claims=claims,
        deterministic_assessments=(
            deterministic_assessments
        ),
        semantic_assessments=semantic_assessments
    )

    # Track assessment provenance separately from
    # the strict assessment schema.

    assessment_methods = {}

    for assessment in deterministic_assessments:

        assessment_methods[
            assessment["claim_id"]
        ] = "deterministic"

    for assessment in semantic_assessments:

        assessment_methods[
            assessment["claim_id"]
        ] = "semantic"

    ordered_methods = {
        claim["claim_id"]: assessment_methods[
            claim["claim_id"]
        ]
        for claim in claims
    }

    # Recalculate metrics using all assessments,
    # not only the semantic subset.

    status_counts = merged_result["status_counts"]

    metrics = calculate_grounding_metrics(
        status_counts
    )

    # Identify the verification method used.

    if not claims:

        verification_method = "none"

    elif deterministic_count and semantic_count:

        verification_method = "hybrid"

    elif deterministic_count:

        verification_method = "deterministic"

    else:

        verification_method = "semantic"

    total_latency = round(
        perf_counter() - start_time,
        4
    )

    return {
        "verification_status": (
            "completed" if claims else "skipped"
        ),
        "verification_method": verification_method,
        "deterministic_verification_performed": (
            deterministic_count > 0
        ),
        "semantic_verification_performed": (
            semantic_result[
                "semantic_verification_performed"
            ]
        ),
        "response_validation_passed": (
            merged_result[
                "response_validation_passed"
            ]
        ),
        "semantic_response_validation_passed": (
            semantic_result[
                "response_validation_passed"
            ]
        ),
        "claim_count": len(claims),
        "deterministic_claim_count": (
            deterministic_count
        ),
        "semantic_claim_count": semantic_count,
        "assessments": merged_result["assessments"],
        "assessment_methods": ordered_methods,
        "status_counts": status_counts,
        **metrics,
        "batch_size": batch_size,
        "batch_count": semantic_result["batch_count"],
        "llm_request_count": (
            semantic_result["llm_request_count"]
        ),
        "batches": semantic_result["batches"],
        "usage": semantic_result["usage"],
        "usage_complete": (
            semantic_result["usage_complete"]
        ),
        "semantic_latency_seconds": (
            semantic_result["latency_seconds"]
        ),
        "latency_seconds": total_latency
    }
