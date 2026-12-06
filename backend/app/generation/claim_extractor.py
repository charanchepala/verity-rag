
import re

from app.generation.citation_validator import (
    CITATION_PATTERN,
    extract_citations
)


TRAILING_CITATION_PATTERN = re.compile(
    r"([.!?])[ \t]+"
    r"((?:\[S[0-9]+\][ \t]*)+)"
)

STANDALONE_CITATION_PATTERN = re.compile(
    r"(?m)^[ \t]*"
    r"((?:\[S[0-9]+\][ \t]*)+)"
    r"$"
)

SENTENCE_BOUNDARY_PATTERN = re.compile(
    r"(?<=[.!?])\s+|\n+"
)

LIST_PREFIX_PATTERN = re.compile(
    r"(?m)^[ \t]*(?:[-*•]|\d+[.)])[ \t]+"
)

HEADING_PATTERN = re.compile(
    r"^#{1,6}[ \t]+"
)

ABBREVIATION_PATTERN = re.compile(
    r"\b(?:e\.g\.|i\.e\.|etc\.|"
    r"Mr\.|Mrs\.|Ms\.|Dr\.|Prof\.|"
    r"vs\.|Fig\.|No\.)",
    re.IGNORECASE
)

CITATION_CANDIDATE_PATTERN = re.compile(
    r"\[[sS][^\[\]\n]*\]"
)


def normalize_citation_positions(
    answer: str
) -> str:
    """
    Normalize trailing citation positions.
    """

    if not isinstance(answer, str):
        raise TypeError("Answer must be a string.")

    # Attach citation-only lines to the preceding
    # non-empty line when one exists.

    lines = []

    for line in answer.splitlines():

        stripped_line = line.strip()

        if (
            lines
            and lines[-1].strip()
            and STANDALONE_CITATION_PATTERN.fullmatch(
                stripped_line
            )
        ):
            lines[-1] += " " + stripped_line

        else:
            lines.append(line)

    answer = "\n".join(lines)

    def replace_match(match):

        punctuation = match.group(1)

        citations = match.group(2).strip()

        return f" {citations}{punctuation} "

    return TRAILING_CITATION_PATTERN.sub(
        replace_match,
        answer
    ).strip()


def protect_abbreviations(
    text: str
) -> tuple[str, str]:
    """
    Temporarily protect abbreviation periods
    from sentence segmentation.
    """

    placeholder = "__VERITY_DOT__"

    while placeholder in text:
        placeholder += "_"

    def replace_match(match):

        return match.group(0).replace(
            ".",
            placeholder
        )

    protected_text = ABBREVIATION_PATTERN.sub(
        replace_match,
        text
    )

    return protected_text, placeholder


def extract_claims(answer: str) -> dict:
    """
    Extract sentence-level claim candidates,
    associate citations, and report extraction
    warnings and malformed references.
    """

    normalized_answer = normalize_citation_positions(
        answer
    )

    # Remove list markers before sentence splitting.

    normalized_answer = LIST_PREFIX_PATTERN.sub(
        "",
        normalized_answer
    )

    # Detect malformed citation-like references.

    malformed_citations = [
        match.group(0)
        for match in CITATION_CANDIDATE_PATTERN.finditer(
            normalized_answer
        )
        if not CITATION_PATTERN.fullmatch(
            match.group(0)
        )
    ]

    malformed_citations = list(
        dict.fromkeys(malformed_citations)
    )

    protected_answer, placeholder = (
        protect_abbreviations(normalized_answer)
    )

    segments = SENTENCE_BOUNDARY_PATTERN.split(
        protected_answer
    )

    claims = []
    headings = []
    warnings = []

    for segment in segments:

        segment = segment.replace(
            placeholder,
            "."
        ).strip()

        if not segment:
            continue

        cited_ids = extract_citations(segment)

        unique_cited_ids = list(
            dict.fromkeys(cited_ids)
        )

        is_heading = bool(
            HEADING_PATTERN.match(segment)
        )

        claim_text = CITATION_PATTERN.sub(
            "",
            segment
        )

        claim_text = HEADING_PATTERN.sub(
            "",
            claim_text
        )

        claim_text = re.sub(
            r"\s+",
            " ",
            claim_text
        ).strip()

        claim_text = re.sub(
            r"\s+([.!?,;:])",
            r"\1",
            claim_text
        )

        if not claim_text:
            continue

        if not any(
            character.isalnum()
            for character in claim_text
        ):
            continue

        if is_heading:

            headings.append({
                "text": claim_text,
                "original_text": segment,
                "cited_ids": unique_cited_ids
            })

        claim = {
            "claim_id": f"C{len(claims) + 1}",
            "claim_text": claim_text,
            "original_text": segment,
            "cited_ids": unique_cited_ids,
            "citation_count": len(cited_ids),
            "has_citations": bool(cited_ids),
            "is_heading": is_heading
        }

        claims.append(claim)

    cited_claim_count = sum(
        claim["has_citations"]
        for claim in claims
    )

    uncited_claim_count = (
        len(claims) - cited_claim_count
    )

    original_citations = extract_citations(answer)

    associated_citation_count = sum(
        claim["citation_count"]
        for claim in claims
    )

    unassociated_citation_count = (
        len(original_citations)
        - associated_citation_count
    )

    if malformed_citations:
        warnings.append("malformed_citations")

    if unassociated_citation_count > 0:
        warnings.append("unassociated_citations")

    if headings:
        warnings.append("headings_require_classification")

    return {
        "claims": claims,
        "claim_count": len(claims),
        "cited_claim_count": cited_claim_count,
        "uncited_claim_count": uncited_claim_count,
        "headings": headings,
        "heading_count": len(headings),
        "malformed_citations": malformed_citations,
        "associated_citation_count": (
            associated_citation_count
        ),
        "unassociated_citation_count": (
            unassociated_citation_count
        ),
        "warnings": warnings
    }
