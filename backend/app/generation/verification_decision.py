
import json

from app.generation.citation_validator import (
    validate_citations
)

from app.generation.claim_evidence_mapper import (
    map_claims_to_evidence
)

from app.generation.deterministic_grounding import (
    CANONICAL_ABSTENTION,
    normalize_whitespace,
    classify_deterministic_claim
)

from app.generation.grounding_response_parser import (
    parse_grounding_response,
    GroundingResponseError
)

from app.generation.grounding_verifier import (
    calculate_grounding_metrics
)


VERIFICATION_FAILURE_RESPONSE = (
    "I could not verify the generated answer "
    "against the provided evidence."
)


BLOCKING_GROUNDING_STATUSES = {
    "partially_supported",
    "unsupported",
    "contradicted",
    "unverifiable"
}


def build_decision(
    decision: str,
    answer: str,
    reasons: list[str],
    blocked_claims: list[dict] | None = None,
    grounding_coverage: float | None = None
) -> dict:
    """
    Construct a consistent verification decision.
    """

    if decision not in {
        "accepted",
        "abstained",
        "rejected"
    }:

        raise ValueError(
            f"Unknown verification decision: {decision}"
        )

    if decision == "accepted":

        final_answer = answer

    elif decision == "abstained":

        final_answer = CANONICAL_ABSTENTION

    else:

        final_answer = VERIFICATION_FAILURE_RESPONSE

    return {
        "decision": decision,
        "verification_passed": (
            decision == "accepted"
        ),
        "answer_release_allowed": (
            decision == "accepted"
        ),
        "is_abstention": (
            decision == "abstained"
        ),
        "final_answer": final_answer,
        "reasons": list(dict.fromkeys(reasons)),
        "blocked_claims": (
            blocked_claims
            if blocked_claims is not None
            else []
        ),
        "grounding_coverage": grounding_coverage
    }


def evaluate_verification_decision(
    generation_result: dict,
    grounding_result: dict | None = None
) -> dict:
    """
    Decide whether a generated answer may be released.

    Apply structural citation checks, claim mapping
    checks and strict grounding acceptance rules.

    Never accept an answer based only on aggregate
    grounding coverage.
    """

    if not isinstance(generation_result, dict):

        raise TypeError(
            "Generation result must be a dictionary."
        )

    answer = generation_result["answer"]

    sources = generation_result["sources"]

    generation_status = generation_result["status"]

    finish_reason = generation_result["finish_reason"]

    if not isinstance(answer, str):

        raise TypeError(
            "Generated answer must be a string."
        )

    if not isinstance(sources, list):

        raise TypeError(
            "Sources must be a list."
        )

    reasons = []

    blocked_claims = []

    # ======================================================
    # STAGE 1: GENERATION VALIDATION
    # ======================================================

    if generation_status not in {
        "generated",
        "insufficient_context",
        "incomplete"
    }:

        return build_decision(
            decision="rejected",
            answer=answer,
            reasons=["invalid_generation_status"]
        )

    if not answer.strip():

        reasons.append("empty_answer")

    if generation_status == "incomplete":

        reasons.append("incomplete_generation")

    if generation_status == "generated":

        if finish_reason != "stop":

            reasons.append(
                "unsuccessful_generation_finish"
            )

    if reasons:

        return build_decision(
            decision="rejected",
            answer=answer,
            reasons=reasons
        )

    # ======================================================
    # STAGE 2: STRUCTURAL CITATION VALIDATION
    # ======================================================

    citation_result = validate_citations(
        answer,
        sources,
        generation_status
    )

    if not citation_result[
        "citation_validation_passed"
    ]:

        reasons.append(
            "citation_validation_failed"
        )

        reasons.extend(
            citation_result["errors"]
        )

    # ======================================================
    # STAGE 3: CLAIM AND EVIDENCE VALIDATION
    # ======================================================

    mapping_result = map_claims_to_evidence(
        answer=answer,
        sources=sources
    )

    claims = mapping_result["claims"]

    if mapping_result["malformed_citations"]:

        reasons.append("malformed_citations")

    if mapping_result[
        "unassociated_citation_count"
    ] > 0:

        reasons.append("unassociated_citations")

    if mapping_result["unmapped_source_count"] > 0:

        reasons.append("unmapped_citations")

    if not claims:

        reasons.append("no_claim_candidates")

    if reasons:

        return build_decision(
            decision="rejected",
            answer=answer,
            reasons=reasons
        )

    # ======================================================
    # STAGE 4: CANONICAL ABSTENTION
    # ======================================================

    is_canonical_abstention = (
        normalize_whitespace(answer)
        == normalize_whitespace(
            CANONICAL_ABSTENTION
        )
    )

    if generation_status == "insufficient_context":

        if not is_canonical_abstention:

            reasons.append(
                "invalid_abstention_response"
            )

        if citation_result["citation_count"] > 0:

            reasons.append(
                "unexpected_abstention_citations"
            )

        valid_finish = (
            finish_reason == "stop"
            or (
                finish_reason is None
                and not sources
            )
        )

        if not valid_finish:

            reasons.append(
                "unsuccessful_abstention_finish"
            )

        if reasons:

            return build_decision(
                decision="rejected",
                answer=answer,
                reasons=reasons
            )

        return build_decision(
            decision="abstained",
            answer=answer,
            reasons=["insufficient_context"]
        )


    # ======================================================
    # STRICT ABSTENTION POLICY
    # ======================================================

    normalized_answer = normalize_whitespace(answer)

    normalized_abstention = normalize_whitespace(
        CANONICAL_ABSTENTION
    )

    if generation_status == "generated":

        if normalized_abstention in normalized_answer:

            return build_decision(
                decision="rejected",
                answer=answer,
                reasons=[
                    "mixed_abstention_response"
                ]
            )


    # ======================================================
    # STAGE 5: GROUNDING REPORT VALIDATION
    # ======================================================

    if not isinstance(grounding_result, dict):

        return build_decision(
            decision="rejected",
            answer=answer,
            reasons=["missing_grounding_report"]
        )

    if grounding_result.get(
        "verification_status"
    ) != "completed":

        reasons.append(
            "grounding_verification_incomplete"
        )

    if grounding_result.get(
        "response_validation_passed"
    ) is not True:

        reasons.append(
            "grounding_response_validation_failed"
        )

    if grounding_result.get(
        "claim_count"
    ) != len(claims):

        reasons.append(
            "grounding_claim_count_mismatch"
        )

    if grounding_result.get(
        "assessment_count"
    ) != len(claims):

        reasons.append(
            "grounding_assessment_count_mismatch"
        )

    if grounding_result.get(
        "semantic_verification_performed"
    ) is not True:

        reasons.append(
            "semantic_verification_not_performed"
        )

    if grounding_result.get(
        "semantic_response_validation_passed"
    ) is not True:

        reasons.append(
            "semantic_response_validation_failed"
        )

    assessments = grounding_result.get(
        "assessments"
    )

    methods = grounding_result.get(
        "assessment_methods"
    )

    if not isinstance(assessments, list):

        reasons.append(
            "invalid_grounding_assessments"
        )

    if not isinstance(methods, dict):

        reasons.append(
            "invalid_assessment_methods"
        )

    if reasons:

        return build_decision(
            decision="rejected",
            answer=answer,
            reasons=reasons
        )

    expected_claim_ids = [
        claim["claim_id"]
        for claim in claims
    ]

    if set(methods) != set(expected_claim_ids):

        return build_decision(
            decision="rejected",
            answer=answer,
            reasons=[
                "assessment_method_coverage_mismatch"
            ]
        )

    # Revalidate assessments against the actual
    # claims and their associated evidence.

    try:

        serialized = json.dumps(
            {"assessments": assessments},
            ensure_ascii=False,
            allow_nan=False
        )

        validated = parse_grounding_response(
            response_text=serialized,
            claims=claims
        )

    except (
        GroundingResponseError,
        TypeError,
        ValueError
    ):

        return build_decision(
            decision="rejected",
            answer=answer,
            reasons=["invalid_grounding_report"]
        )

    # Recalculate metrics instead of trusting
    # aggregate values in the supplied report.

    status_counts = validated["status_counts"]

    metrics = calculate_grounding_metrics(
        status_counts
    )

    grounding_coverage = metrics[
        "grounding_coverage"
    ]


    reported_status_counts = grounding_result.get(
        "status_counts"
    )

    if (
        not isinstance(reported_status_counts, dict)
        or reported_status_counts != status_counts
        or any(
            type(count) is not int
            for count in reported_status_counts.values()
        )
    ):

        reasons.append(
            "grounding_status_counts_mismatch"
        )



    for key, value in metrics.items():

        reported_value = grounding_result.get(key)

        if (
            key not in grounding_result
            or type(reported_value) is not type(value)
            or reported_value != value
        ):

            reasons.append(
                f"grounding_metric_mismatch:{key}"
            )


    # ======================================================
    # STAGE 6: CLAIM-LEVEL ACCEPTANCE POLICY
    # ======================================================

    for claim, assessment in zip(
        claims,
        validated["assessments"]
    ):

        claim_id = claim["claim_id"]

        status = assessment["grounding_status"]

        method = methods[claim_id]

        claim_reasons = []

        deterministic_assessment = (
            classify_deterministic_claim(claim)
        )

        expected_method = (
            "deterministic"
            if deterministic_assessment is not None
            else "semantic"
        )

        if method != expected_method:

            claim_reasons.append(
                "invalid_assessment_provenance"
            )

        if method == "deterministic":

            if (
                deterministic_assessment is None
                or assessment
                != deterministic_assessment
            ):

                claim_reasons.append(
                    "invalid_deterministic_assessment"
                )

        elif method == "semantic":

            if status in BLOCKING_GROUNDING_STATUSES:

                claim_reasons.append(
                    f"grounding_{status}"
                )


            elif status == "supported":

                if claim[
                    "association_status"
                ] != "fully_mapped":

                    claim_reasons.append(
                        "incomplete_evidence_mapping"
                    )

                if not claim["has_evidence"]:

                    claim_reasons.append(
                        "missing_claim_evidence"
                    )

                cited_source_ids = set(
                    claim["cited_ids"]
                )

                supporting_source_ids = set(
                    assessment["supporting_source_ids"]
                )

                if cited_source_ids != supporting_source_ids:

                    claim_reasons.append(
                        "unsupported_additional_citations"
                    )


            elif status == "not_applicable":

                # Strict initial policy:
                # do not automatically trust an
                # LLM-generated exemption.

                claim_reasons.append(
                    "unconfirmed_semantic_exemption"
                )

        else:

            claim_reasons.append(
                "unknown_assessment_method"
            )

        if claim_reasons:

            reasons.extend(claim_reasons)

            blocked_claims.append({
                "claim_id": claim_id,
                "claim_text": claim["claim_text"],
                "grounding_status": status,
                "assessment_method": method,
                "reasons": claim_reasons
            })

    # ======================================================
    # STAGE 7: FINAL DECISION
    # ======================================================

    if metrics["applicable_claim_count"] == 0:

        reasons.append(
            "no_applicable_factual_claims"
        )

    if not metrics[
        "all_applicable_claims_supported"
    ]:

        reasons.append(
            "not_all_factual_claims_supported"
        )

    if reasons:

        return build_decision(
            decision="rejected",
            answer=answer,
            reasons=reasons,
            blocked_claims=blocked_claims,
            grounding_coverage=grounding_coverage
        )

    return build_decision(
        decision="accepted",
        answer=answer,
        reasons=[
            "all_verification_requirements_satisfied"
        ],
        grounding_coverage=grounding_coverage
    )
