
import re


CITATION_PATTERN = re.compile(r"\[(S[0-9]+)\]")


def extract_citations(answer: str) -> list[str]:
    """
    Extract citation identifiers from a normalized answer.

    Returns citations in their original order,
    including repeated occurrences.
    """

    if not isinstance(answer, str):
        raise TypeError("Answer must be a string.")

    return CITATION_PATTERN.findall(answer)


def validate_source_ids(
    answer: str,
    sources: list[dict]
) -> dict:
    """
    Validate extracted citation identifiers against
    the available source identifiers.

    Preserves citation occurrence order and returns
    unique valid and invalid identifiers.
    """

    cited_ids = extract_citations(answer)

    available_ids = {
        source["source_id"]
        for source in sources
    }

    unique_cited_ids = list(
        dict.fromkeys(cited_ids)
    )

    valid_ids = [
        source_id
        for source_id in unique_cited_ids
        if source_id in available_ids
    ]

    invalid_ids = [
        source_id
        for source_id in unique_cited_ids
        if source_id not in available_ids
    ]

    unused_ids = [
        source_id
        for source_id in dict.fromkeys(
            source["source_id"]
            for source in sources
        )
        if source_id not in unique_cited_ids
    ]

    return {
        "cited_ids": cited_ids,
        "unique_cited_ids": unique_cited_ids,
        "available_ids": sorted(available_ids),
        "valid_ids": valid_ids,
        "invalid_ids": invalid_ids,
        "unused_ids": unused_ids,
        "citation_count": len(cited_ids),
        "unique_citation_count": len(unique_cited_ids),
        "valid_citation_count": len(valid_ids),
        "invalid_citation_count": len(invalid_ids),
        "all_citations_valid": not invalid_ids
    }


SUPPORTED_ANSWER_STATUSES = {
    "generated",
    "insufficient_context",
    "incomplete"
}


def validate_citation_presence(
    answer: str,
    status: str
) -> dict:
    """
    Determine whether an answer contains citations
    when citations are required.

    This function checks citation presence only.
    It does not validate source identifiers or
    factual grounding.
    """

    if not isinstance(status, str):
        raise TypeError("Status must be a string.")

    if status not in SUPPORTED_ANSWER_STATUSES:
        raise ValueError(
            f"Unsupported answer status: {status}"
        )

    cited_ids = extract_citations(answer)

    citation_required = status in {
        "generated",
        "incomplete"
    }

    has_citations = len(cited_ids) > 0

    missing_citations = (
        citation_required and not has_citations
    )

    return {
        "answer_status": status,
        "citation_required": citation_required,
        "has_citations": has_citations,
        "citation_count": len(cited_ids),
        "missing_citations": missing_citations,
        "citation_presence_valid": not missing_citations
    }


def validate_citations(
    answer: str,
    sources: list[dict],
    status: str
) -> dict:
    """
    Combine source identifier validation and
    citation presence validation into a single
    structured report.

    This validates citation structure only,
    not semantic or factual grounding.
    """

    presence_result = validate_citation_presence(
        answer=answer,
        status=status
    )

    source_result = validate_source_ids(
        answer=answer,
        sources=sources
    )

    errors = []
    warnings = []

    if source_result["invalid_ids"]:
        errors.append("invalid_source_ids")

    if presence_result["missing_citations"]:
        errors.append("missing_required_citations")

    if status == "incomplete":
        warnings.append("incomplete_answer")

    if (
        status == "insufficient_context"
        and presence_result["has_citations"]
    ):
        warnings.append(
            "unexpected_citations_in_fallback"
        )

    citation_validation_passed = (
        len(errors) == 0
    )

    return {
        "answer_status": status,

        "citation_validation_passed": (
            citation_validation_passed
        ),

        "citation_required": (
            presence_result["citation_required"]
        ),

        "has_citations": (
            presence_result["has_citations"]
        ),

        "missing_citations": (
            presence_result["missing_citations"]
        ),

        "citation_presence_valid": (
            presence_result["citation_presence_valid"]
        ),

        "all_citations_valid": (
            source_result["all_citations_valid"]
        ),

        "cited_ids": source_result["cited_ids"],

        "unique_cited_ids": (
            source_result["unique_cited_ids"]
        ),

        "available_ids": (
            source_result["available_ids"]
        ),

        "valid_ids": source_result["valid_ids"],

        "invalid_ids": source_result["invalid_ids"],

        "unused_ids": source_result["unused_ids"],

        "citation_count": (
            source_result["citation_count"]
        ),

        "unique_citation_count": (
            source_result["unique_citation_count"]
        ),

        "valid_citation_count": (
            source_result["valid_citation_count"]
        ),

        "invalid_citation_count": (
            source_result["invalid_citation_count"]
        ),

        "errors": errors,

        "warnings": warnings
    }
