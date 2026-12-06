
from app.generation.claim_extractor import (
    extract_claims
)

from app.generation.evidence_mapper import (
    map_citations_to_evidence
)


def map_claims_to_evidence(
    answer: str,
    sources: list[dict]
) -> dict:
    """
    Extract claim candidates and associate each
    claim with its corresponding cited evidence.

    Evidence association is structural and does
    not establish factual or semantic grounding.
    """

    extraction_result = extract_claims(answer)

    evidence_result = map_citations_to_evidence(
        answer=answer,
        sources=sources
    )

    evidence_lookup = {
        evidence["source_id"]: evidence
        for evidence in evidence_result["mapped_evidence"]
    }

    mapped_claims = []

    status_counts = {
        "fully_mapped": 0,
        "partially_mapped": 0,
        "unmapped": 0,
        "uncited": 0
    }

    for claim in extraction_result["claims"]:

        cited_ids = claim["cited_ids"]

        valid_ids = []
        invalid_ids = []
        claim_evidence = []

        for source_id in cited_ids:

            evidence = evidence_lookup.get(
                source_id
            )

            if evidence is None:

                invalid_ids.append(source_id)

                continue

            valid_ids.append(source_id)

            claim_evidence.append({
                "source_id": evidence["source_id"],
                "document_id": evidence["document_id"],
                "chunk_id": evidence["chunk_id"],
                "chunk_index": evidence["chunk_index"],
                "page_number": evidence["page_number"],
                "page_end": evidence.get("page_end"),
                "content": evidence["content"]
            })

        if not cited_ids:

            association_status = "uncited"

        elif valid_ids and not invalid_ids:

            association_status = "fully_mapped"

        elif valid_ids and invalid_ids:

            association_status = "partially_mapped"

        else:

            association_status = "unmapped"

        status_counts[association_status] += 1

        mapped_claim = {
            **claim,
            "valid_cited_ids": valid_ids,
            "invalid_cited_ids": invalid_ids,
            "evidence": claim_evidence,
            "evidence_count": len(claim_evidence),
            "has_evidence": bool(claim_evidence),
            "association_status": association_status
        }

        mapped_claims.append(mapped_claim)

    claim_count = len(mapped_claims)

    claims_with_evidence = sum(
        claim["has_evidence"]
        for claim in mapped_claims
    )

    claims_without_evidence = (
        claim_count - claims_with_evidence
    )

    if claim_count > 0:

        citation_coverage = round(
            extraction_result["cited_claim_count"]
            / claim_count,
            4
        )

        evidence_coverage = round(
            claims_with_evidence / claim_count,
            4
        )

        full_mapping_coverage = round(
            status_counts["fully_mapped"] / claim_count,
            4
        )

    else:

        citation_coverage = None
        evidence_coverage = None
        full_mapping_coverage = None

    all_claims_fully_mapped = (
        claim_count > 0
        and status_counts["fully_mapped"] == claim_count
    )

    return {
        "claims": mapped_claims,
        "claim_count": claim_count,
        "cited_claim_count": (
            extraction_result["cited_claim_count"]
        ),
        "uncited_claim_count": (
            extraction_result["uncited_claim_count"]
        ),
        "claims_with_evidence": claims_with_evidence,
        "claims_without_evidence": claims_without_evidence,
        "fully_mapped_claim_count": (
            status_counts["fully_mapped"]
        ),
        "partially_mapped_claim_count": (
            status_counts["partially_mapped"]
        ),
        "unmapped_claim_count": (
            status_counts["unmapped"]
        ),
        "citation_coverage": citation_coverage,
        "evidence_coverage": evidence_coverage,
        "full_mapping_coverage": full_mapping_coverage,
        "all_claims_fully_mapped": (
            all_claims_fully_mapped
        ),
        "mapped_source_count": (
            evidence_result["mapped_source_count"]
        ),
        "unmapped_source_count": (
            evidence_result["unmapped_source_count"]
        ),
        "unmapped_source_ids": (
            evidence_result["unmapped_ids"]
        ),
        "all_citations_mapped": (
            evidence_result["all_citations_mapped"]
        ),
        "heading_count": (
            extraction_result["heading_count"]
        ),
        "headings": extraction_result["headings"],
        "malformed_citations": (
            extraction_result["malformed_citations"]
        ),
        "associated_citation_count": (
            extraction_result["associated_citation_count"]
        ),
        "unassociated_citation_count": (
            extraction_result["unassociated_citation_count"]
        ),
        "warnings": extraction_result["warnings"]
    }
