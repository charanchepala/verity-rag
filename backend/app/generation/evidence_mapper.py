
from collections import Counter

from app.generation.citation_validator import (
    extract_citations
)


def map_citations_to_evidence(
    answer: str,
    sources: list[dict]
) -> dict:
    """
    Map citation identifiers in a normalized answer
    to their corresponding retrieved source evidence.

    Repeated citations are counted, but each cited
    source appears only once in the evidence list.
    """

    cited_ids = extract_citations(answer)

    citation_counts = Counter(cited_ids)

    unique_cited_ids = list(
        dict.fromkeys(cited_ids)
    )

    source_lookup = {}

    for source in sources:

        source_id = source["source_id"]

        if source_id in source_lookup:
            raise ValueError(
                f"Duplicate source identifier: {source_id}"
            )

        source_lookup[source_id] = source

    mapped_evidence = []
    unmapped_ids = []

    for source_id in unique_cited_ids:

        source = source_lookup.get(source_id)

        if source is None:
            unmapped_ids.append(source_id)
            continue
        evidence = {
            "source_id": source_id,
            "document_id": source["document_id"],
            "chunk_id": source["chunk_id"],
            "chunk_index": source["chunk_index"],
            "page_number": source["page_number"],
            "page_end": source.get("page_end"),
            "content": source["content"],
            "citation_frequency": citation_counts[source_id]
        }

        mapped_evidence.append(evidence)

    return {
        "mapped_evidence": mapped_evidence,
        "mapped_source_count": len(mapped_evidence),
        "unmapped_ids": unmapped_ids,
        "unmapped_source_count": len(unmapped_ids),
        "all_citations_mapped": not unmapped_ids
    }
