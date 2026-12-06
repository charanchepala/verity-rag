
import json


GROUNDING_STATUSES = {
    "supported",
    "partially_supported",
    "unsupported",
    "contradicted",
    "not_applicable",
    "unverifiable"
}


REQUIRED_ASSESSMENT_FIELDS = {
    "claim_id",
    "grounding_status",
    "reasoning",
    "supporting_source_ids",
    "contradicting_source_ids"
}


class GroundingResponseError(ValueError):
    """
    Raised when a grounding verification response
    fails structural or consistency validation.
    """
    pass


def reject_duplicate_keys(pairs):

    result = {}

    for key, value in pairs:

        if key in result:

            raise GroundingResponseError(
                f"Duplicate JSON key: {key}"
            )

        result[key] = value

    return result


def reject_invalid_constant(value):

    raise GroundingResponseError(
        f"Invalid JSON constant: {value}"
    )


def validate_source_id_list(
    source_ids: list,
    allowed_source_ids: set,
    claim_id: str,
    field_name: str
) -> list[str]:

    if not isinstance(source_ids, list):

        raise GroundingResponseError(
            f"{claim_id}: {field_name} must be a list."
        )

    seen_ids = set()

    for source_id in source_ids:

        if not isinstance(source_id, str):

            raise GroundingResponseError(
                f"{claim_id}: Source identifiers "
                "must be strings."
            )

        if source_id in seen_ids:

            raise GroundingResponseError(
                f"{claim_id}: Duplicate source "
                f"identifier in {field_name}: {source_id}"
            )

        if source_id not in allowed_source_ids:

            raise GroundingResponseError(
                f"{claim_id}: Unauthorized source "
                f"identifier: {source_id}"
            )

        seen_ids.add(source_id)

    return list(source_ids)


def validate_status_consistency(
    claim_id: str,
    status: str,
    supporting_ids: list[str],
    contradicting_ids: list[str]
) -> None:

    if status in {
        "supported",
        "partially_supported"
    }:

        if not supporting_ids:

            raise GroundingResponseError(
                f"{claim_id}: {status} requires "
                "supporting evidence."
            )

        if contradicting_ids:

            raise GroundingResponseError(
                f"{claim_id}: {status} cannot contain "
                "contradicting evidence."
            )

    elif status == "contradicted":

        if not contradicting_ids:

            raise GroundingResponseError(
                f"{claim_id}: Contradicted status "
                "requires contradicting evidence."
            )

    elif status in {
        "unsupported",
        "not_applicable"
    }:

        if supporting_ids or contradicting_ids:

            raise GroundingResponseError(
                f"{claim_id}: {status} must not contain "
                "supporting or contradicting source IDs."
            )


def parse_grounding_response(
    response_text: str,
    claims: list[dict]
) -> dict:
    """
    Parse and validate a raw grounding response.

    Verify claim identifiers, grounding statuses,
    required fields, source identifiers and
    structural consistency.

    This does not independently establish
    the correctness of semantic judgments.
    """

    if not isinstance(response_text, str):

        raise TypeError(
            "Grounding response must be a string."
        )

    if not response_text.strip():

        raise GroundingResponseError(
            "Grounding response cannot be empty."
        )

    if not isinstance(claims, list):

        raise TypeError("Claims must be a list.")

    if not claims:

        raise ValueError("Claims cannot be empty.")

    # Build trusted claim-to-source lookup.

    claim_lookup = {}

    for claim in claims:

        claim_id = claim["claim_id"]

        if not isinstance(claim_id, str):

            raise TypeError(
                "Claim identifier must be a string."
            )

        if not claim_id.strip():

            raise ValueError(
                "Claim identifier cannot be empty."
            )

        if claim_id in claim_lookup:

            raise ValueError(
                f"Duplicate claim identifier: {claim_id}"
            )

        claim_lookup[claim_id] = {
            evidence["source_id"]
            for evidence in claim["evidence"]
        }

    # Strict JSON parsing.

    try:

        response = json.loads(
            response_text,
            object_pairs_hook=reject_duplicate_keys,
            parse_constant=reject_invalid_constant
        )

    except json.JSONDecodeError as error:

        raise GroundingResponseError(
            "Grounding response contains invalid JSON."
        ) from error

    if not isinstance(response, dict):

        raise GroundingResponseError(
            "Grounding response must be a JSON object."
        )

    if set(response) != {"assessments"}:

        raise GroundingResponseError(
            "Grounding response must contain only "
            "the assessments field."
        )

    assessments = response["assessments"]

    if not isinstance(assessments, list):

        raise GroundingResponseError(
            "Assessments must be a list."
        )

    validated_assessments = {}

    for assessment in assessments:

        if not isinstance(assessment, dict):

            raise GroundingResponseError(
                "Each assessment must be an object."
            )

        actual_fields = set(assessment)

        if actual_fields != REQUIRED_ASSESSMENT_FIELDS:

            missing_fields = (
                REQUIRED_ASSESSMENT_FIELDS
                - actual_fields
            )

            unexpected_fields = (
                actual_fields
                - REQUIRED_ASSESSMENT_FIELDS
            )

            raise GroundingResponseError(
                "Invalid assessment fields. "
                f"Missing: {sorted(missing_fields)}. "
                f"Unexpected: {sorted(unexpected_fields)}."
            )

        claim_id = assessment["claim_id"]

        if not isinstance(claim_id, str):

            raise GroundingResponseError(
                "Assessment claim ID must be a string."
            )

        if claim_id not in claim_lookup:

            raise GroundingResponseError(
                f"Unknown claim identifier: {claim_id}"
            )

        if claim_id in validated_assessments:

            raise GroundingResponseError(
                f"Duplicate assessment: {claim_id}"
            )

        status = assessment["grounding_status"]

        if (
            not isinstance(status, str)
            or status not in GROUNDING_STATUSES
        ):

            raise GroundingResponseError(
                f"{claim_id}: Invalid grounding "
                f"status: {status}"
            )

        reasoning = assessment["reasoning"]

        if (
            not isinstance(reasoning, str)
            or not reasoning.strip()
        ):

            raise GroundingResponseError(
                f"{claim_id}: Reasoning must be "
                "a non-empty string."
            )

        allowed_source_ids = claim_lookup[claim_id]

        supporting_ids = validate_source_id_list(
            source_ids=assessment["supporting_source_ids"],
            allowed_source_ids=allowed_source_ids,
            claim_id=claim_id,
            field_name="supporting_source_ids"
        )

        contradicting_ids = validate_source_id_list(
            source_ids=assessment["contradicting_source_ids"],
            allowed_source_ids=allowed_source_ids,
            claim_id=claim_id,
            field_name="contradicting_source_ids"
        )

        validate_status_consistency(
            claim_id=claim_id,
            status=status,
            supporting_ids=supporting_ids,
            contradicting_ids=contradicting_ids
        )

        validated_assessments[claim_id] = {
            "claim_id": claim_id,
            "grounding_status": status,
            "reasoning": reasoning.strip(),
            "supporting_source_ids": supporting_ids,
            "contradicting_source_ids": contradicting_ids
        }

    # Verify every supplied claim was assessed.

    missing_claim_ids = [
        claim_id
        for claim_id in claim_lookup
        if claim_id not in validated_assessments
    ]

    if missing_claim_ids:

        raise GroundingResponseError(
            f"Missing claim assessments: {missing_claim_ids}"
        )

    # Restore the original claim order.

    ordered_assessments = [
        validated_assessments[claim_id]
        for claim_id in claim_lookup
    ]

    status_counts = {
        "supported": 0,
        "partially_supported": 0,
        "unsupported": 0,
        "contradicted": 0,
        "not_applicable": 0,
        "unverifiable": 0
    }

    for assessment in ordered_assessments:

        status_counts[
            assessment["grounding_status"]
        ] += 1

    return {
        "assessments": ordered_assessments,
        "assessment_count": len(ordered_assessments),
        "status_counts": status_counts,
        "response_validation_passed": True
    }
