
import json
from copy import deepcopy

from app.generation.evidence_mapper import (
    map_citations_to_evidence
)


SOURCES = [
    {
        "source_id": "S1",
        "document_id": "document-001",
        "chunk_id": "chunk-001",
        "chunk_index": 6,
        "page_number": 4,
        "content": (
            "Authentication establishes who or what "
            "is requesting access. Multifactor "
            "authentication combines independent factors."
        )
    },
    {
        "source_id": "S2",
        "document_id": "document-001",
        "chunk_id": "chunk-002",
        "chunk_index": 1,
        "page_number": 2,
        "content": (
            "Users should create a unique password "
            "for every important account."
        )
    },
    {
        "source_id": "S3",
        "document_id": "document-002",
        "chunk_id": "chunk-003",
        "chunk_index": 3,
        "page_number": 3,
        "content": (
            "PostgreSQL supports SQL, transactions, "
            "constraints and indexing."
        )
    }
]


# Format:
# name, answer, sources, expected_mapped_ids,
# expected_unmapped_ids, expected_frequencies

TEST_CASES = [
    (
        "Single valid citation",
        "Authentication verifies identity. [S1]",
        SOURCES,
        ["S1"],
        [],
        {"S1": 1}
    ),
    (
        "Multiple valid citations",
        "Claim A [S1]. Claim B [S2].",
        SOURCES,
        ["S1", "S2"],
        [],
        {"S1": 1, "S2": 1}
    ),
    (
        "All available sources cited",
        "Claim A [S1]. Claim B [S2]. Claim C [S3].",
        SOURCES,
        ["S1", "S2", "S3"],
        [],
        {"S1": 1, "S2": 1, "S3": 1}
    ),
    (
        "Repeated citation",
        "Claim A [S1]. Claim B [S1]. Claim C [S1].",
        SOURCES,
        ["S1"],
        [],
        {"S1": 3}
    ),
    (
        "Repeated multiple citations",
        "Claim A [S1]. Claim B [S2]. Claim C [S1].",
        SOURCES,
        ["S1", "S2"],
        [],
        {"S1": 2, "S2": 1}
    ),
    (
        "Preserve first-citation order",
        "Claim A [S3]. Claim B [S1]. Claim C [S2].",
        SOURCES,
        ["S3", "S1", "S2"],
        [],
        {"S3": 1, "S1": 1, "S2": 1}
    ),
    (
        "Single invalid citation",
        "Unsupported claim [S99].",
        SOURCES,
        [],
        ["S99"],
        {}
    ),
    (
        "Mixed valid and invalid citations",
        "Claim A [S1]. Claim B [S99].",
        SOURCES,
        ["S1"],
        ["S99"],
        {"S1": 1}
    ),
    (
        "Repeated invalid citations",
        "Claim A [S99]. Claim B [S99].",
        SOURCES,
        [],
        ["S99"],
        {}
    ),
    (
        "Multiple invalid citations",
        "Claim A [S99]. Claim B [S98]. Claim C [S99].",
        SOURCES,
        [],
        ["S99", "S98"],
        {}
    ),
    (
        "Answer without citations",
        "Authentication verifies identity.",
        SOURCES,
        [],
        [],
        {}
    ),
    (
        "Empty answer",
        "",
        SOURCES,
        [],
        [],
        {}
    ),
    (
        "Citations without available sources",
        "Claim A [S1]. Claim B [S2].",
        [],
        [],
        ["S1", "S2"],
        {}
    ),
    (
        "No citations and no sources",
        "",
        [],
        [],
        [],
        {}
    ),
    (
        "Malformed citations",
        "Invalid references [Sx] [S-1].",
        SOURCES,
        [],
        [],
        {}
    ),
    (
        "Non-consecutive source identifiers",
        "Claim A [S3]. Claim B [S1].",
        [SOURCES[0], SOURCES[2]],
        ["S3", "S1"],
        [],
        {"S3": 1, "S1": 1}
    ),
    (
        "Evidence from multiple documents",
        "Authentication [S1]. PostgreSQL [S3].",
        SOURCES,
        ["S1", "S3"],
        [],
        {"S1": 1, "S3": 1}
    ),
    (
        "Zero and leading-zero identifiers",
        "Invalid references [S0] [S01].",
        SOURCES,
        [],
        ["S0", "S01"],
        {}
    ),
    (
        "Adjacent citations",
        "Combined evidence [S1][S2][S1].",
        SOURCES,
        ["S1", "S2"],
        [],
        {"S1": 2, "S2": 1}
    ),
    (
        "Multiline answer",
        "Claim A [S2].\n\nClaim B [S3].\nClaim C [S2].",
        SOURCES,
        ["S2", "S3"],
        [],
        {"S2": 2, "S3": 1}
    )
]


print("=" * 75)
print("CITATION-TO-EVIDENCE MAPPING TEST")
print("=" * 75)


passed = 0


for index, case in enumerate(TEST_CASES, start=1):

    (
        name,
        answer,
        sources,
        expected_mapped_ids,
        expected_unmapped_ids,
        expected_frequencies
    ) = case

    print(f"\nTest {index}: {name}")

    original_sources = deepcopy(sources)

    result = map_citations_to_evidence(
        answer=answer,
        sources=sources
    )

    mapped_evidence = result["mapped_evidence"]

    mapped_ids = [
        evidence["source_id"]
        for evidence in mapped_evidence
    ]

    frequencies = {
        evidence["source_id"]:
        evidence["citation_frequency"]
        for evidence in mapped_evidence
    }

    print("Mapped IDs:      ", mapped_ids)
    print("Unmapped IDs:    ", result["unmapped_ids"])
    print("Mapped count:    ", result["mapped_source_count"])
    print("Unmapped count:  ", result["unmapped_source_count"])
    print("Frequencies:     ", frequencies)
    print("All mapped:      ", result["all_citations_mapped"])

    # Verify mapped identifiers and order

    assert mapped_ids == expected_mapped_ids

    assert result["unmapped_ids"] == (
        expected_unmapped_ids
    )

    assert result["mapped_source_count"] == len(
        expected_mapped_ids
    )

    assert result["unmapped_source_count"] == len(
        expected_unmapped_ids
    )

    assert frequencies == expected_frequencies

    assert result["all_citations_mapped"] == (
        not expected_unmapped_ids
    )

    # Verify evidence metadata and content preservation

    source_lookup = {
        source["source_id"]: source
        for source in original_sources
    }

    for evidence in mapped_evidence:

        original_source = source_lookup[
            evidence["source_id"]
        ]

        expected_evidence = {
            **original_source,
            "page_end": original_source.get("page_end"),
            "citation_frequency": expected_frequencies[
                evidence["source_id"]
            ]
        }

        assert evidence == expected_evidence

    # Verify that source input was not modified

    assert sources == original_sources

    # Verify JSON compatibility

    serialized_result = json.dumps(result)

    restored_result = json.loads(serialized_result)

    assert restored_result == result

    passed += 1

    print("Result: PASSED")


print("\n" + "=" * 75)
print("INVALID INPUT TESTS")
print("=" * 75)


INVALID_CASES = [
    (
        "Duplicate source identifiers",
        "Claim [S1].",
        [SOURCES[0], deepcopy(SOURCES[0])],
        ValueError
    ),
    (
        "Duplicate identifiers with different evidence",
        "Claim [S1].",
        [
            SOURCES[0],
            {
                **SOURCES[1],
                "source_id": "S1"
            }
        ],
        ValueError
    ),
    (
        "Duplicate identifiers without citations",
        "Answer without citations.",
        [SOURCES[0], SOURCES[0]],
        ValueError
    ),
    (
        "None answer",
        None,
        SOURCES,
        TypeError
    ),
    (
        "Integer answer",
        123,
        SOURCES,
        TypeError
    ),
    (
        "Missing source identifier",
        "Claim [S1].",
        [{"content": "Some evidence."}],
        KeyError
    ),
    (
        "Missing evidence metadata",
        "Claim [S1].",
        [{"source_id": "S1"}],
        KeyError
    ),
    (
        "None sources",
        "Claim [S1].",
        None,
        TypeError
    )
]


for index, case in enumerate(INVALID_CASES, start=1):

    name, answer, sources, expected_error = case

    print(f"\nTest {index}: {name}")

    try:
        map_citations_to_evidence(
            answer=answer,
            sources=sources
        )

    except expected_error as error:

        print("Expected error:", error)
        print("Result: PASSED")

        passed += 1

    else:

        raise AssertionError(
            f"{name}: Expected "
            f"{expected_error.__name__}"
        )


print("\n" + "=" * 75)
print("SAMPLE EVIDENCE MAPPING REPORT")
print("=" * 75)


sample_result = map_citations_to_evidence(
    answer=(
        "Authentication verifies identity. [S1] "
        "MFA combines independent factors. [S1] "
        "PostgreSQL supports transactions. [S3] "
        "Unsupported claim. [S99]"
    ),
    sources=SOURCES
)


print(json.dumps(sample_result, indent=4))


total_tests = len(TEST_CASES) + len(INVALID_CASES)


print("\n" + "=" * 75)
print(f"Tests passed: {passed}/{total_tests}")
print("All citation-to-evidence mapping tests passed.")
print("=" * 75)
