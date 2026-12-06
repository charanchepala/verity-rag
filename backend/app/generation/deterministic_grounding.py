
from app.generation.constants import CANONICAL_ABSTENTION


def normalize_whitespace(text: str) -> str:
    """
    Normalize whitespace without changing
    punctuation or capitalization.
    """

    return " ".join(text.split())


def classify_deterministic_claim(
    claim: dict
) -> dict | None:
    """
    Recognize narrowly defined application-level
    abstentions without calling an LLM.

    Return None when semantic verification
    is still required.
    """

    if not isinstance(claim, dict):

        raise TypeError("Claim must be a dictionary.")

    claim_id = claim["claim_id"]

    claim_text = claim["claim_text"]

    evidence = claim["evidence"]

    is_heading = claim["is_heading"]

    if not isinstance(claim_id, str):

        raise TypeError(
            "Claim identifier must be a string."
        )

    if not claim_id.strip():

        raise ValueError(
            "Claim identifier cannot be empty."
        )

    if not isinstance(claim_text, str):

        raise TypeError(
            "Claim text must be a string."
        )

    if not claim_text.strip():

        raise ValueError(
            "Claim text cannot be empty."
        )

    if not isinstance(evidence, list):

        raise TypeError(
            "Evidence must be a list."
        )

    if type(is_heading) is not bool:

        raise TypeError(
            "Heading indicator must be a boolean."
        )

    # Do not automatically exempt headings.

    if is_heading:

        return None

    # Do not exempt claims containing evidence
    # or associated citation identifiers.

    if evidence:

        return None

    if claim.get("cited_ids"):

        return None

    if claim.get("has_citations"):

        return None

    # When original text is available, ensure
    # normalization has not hidden extra content.

    original_text = claim.get(
        "original_text",
        claim_text
    )

    if not isinstance(original_text, str):

        raise TypeError(
            "Original claim text must be a string."
        )

    expected_text = normalize_whitespace(
        CANONICAL_ABSTENTION
    )

    normalized_claim = normalize_whitespace(
        claim_text
    )

    normalized_original = normalize_whitespace(
        original_text
    )

    if normalized_claim != expected_text:

        return None

    if normalized_original != expected_text:

        return None

    return {
        "claim_id": claim_id,
        "grounding_status": "not_applicable",
        "reasoning": (
            "The claim matches the application's "
            "canonical abstention response and "
            "contains no associated evidence or "
            "citations."
        ),
        "supporting_source_ids": [],
        "contradicting_source_ids": []
    }


def partition_grounding_claims(
    claims: list[dict]
) -> dict:
    """
    Separate deterministic assessments from
    candidates requiring semantic verification.
    """

    if not isinstance(claims, list):

        raise TypeError("Claims must be a list.")

    deterministic_assessments = []

    semantic_claims = []

    seen_claim_ids = set()

    for claim in claims:

        assessment = classify_deterministic_claim(
            claim
        )

        claim_id = claim["claim_id"]

        if claim_id in seen_claim_ids:

            raise ValueError(
                f"Duplicate claim identifier: {claim_id}"
            )

        seen_claim_ids.add(claim_id)

        if assessment is None:

            semantic_claims.append(claim)

        else:

            deterministic_assessments.append(
                assessment
            )

    return {
        "deterministic_assessments": (
            deterministic_assessments
        ),
        "semantic_claims": semantic_claims,
        "claim_count": len(claims),
        "deterministic_claim_count": (
            len(deterministic_assessments)
        ),
        "semantic_claim_count": len(semantic_claims)
    }
