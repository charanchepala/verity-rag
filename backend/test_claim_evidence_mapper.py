
import json
from copy import deepcopy

from app.generation.claim_evidence_mapper import (
    map_claims_to_evidence
)


SOURCES = [
    {
        "source_id": "S1",
        "document_id": "document-001",
        "chunk_id": "chunk-001",
        "chunk_index": 6,
        "page_number": 4,
        "content": (
            "Authentication establishes who or what is "
            "requesting access. Multifactor authentication "
            "combines independent factors."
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


# Expected claim format:
# (association_status, valid_ids, invalid_ids)

TEST_CASES = [
    (
        "Single fully mapped claim",
        "Authentication verifies identity [S1].",
        SOURCES,
        [
            ("fully_mapped", ["S1"], [])
        ]
    ),
    (
        "Multiple fully mapped claims",
        "Authentication verifies identity [S1]. "
        "Passwords should be unique [S2].",
        SOURCES,
        [
            ("fully_mapped", ["S1"], []),
            ("fully_mapped", ["S2"], [])
        ]
    ),
    (
        "Multiple sources for one claim",
        "Combined security evidence [S1][S2].",
        SOURCES,
        [
            ("fully_mapped", ["S1", "S2"], [])
        ]
    ),
    (
        "Preserve citation order",
        "Combined evidence [S3][S1][S2].",
        SOURCES,
        [
            ("fully_mapped", ["S3", "S1", "S2"], [])
        ]
    ),
    (
        "Repeated citation",
        "Authentication verifies identity [S1][S1].",
        SOURCES,
        [
            ("fully_mapped", ["S1"], [])
        ]
    ),
    (
        "Same evidence across multiple claims",
        "Authentication verifies identity [S1]. "
        "MFA combines independent factors [S1].",
        SOURCES,
        [
            ("fully_mapped", ["S1"], []),
            ("fully_mapped", ["S1"], [])
        ]
    ),
    (
        "Single invalid citation",
        "Unsupported claim [S99].",
        SOURCES,
        [
            ("unmapped", [], ["S99"])
        ]
    ),
    (
        "Multiple invalid citations",
        "Unsupported claim [S99][S98].",
        SOURCES,
        [
            ("unmapped", [], ["S99", "S98"])
        ]
    ),
    (
        "Partially mapped claim",
        "Authentication verifies identity [S1][S99].",
        SOURCES,
        [
            ("partially_mapped", ["S1"], ["S99"])
        ]
    ),
    (
        "Repeated invalid citation",
        "Unsupported claim [S99][S99].",
        SOURCES,
        [
            ("unmapped", [], ["S99"])
        ]
    ),
    (
        "Uncited claim",
        "Authentication verifies identity.",
        SOURCES,
        [
            ("uncited", [], [])
        ]
    ),
    (
        "Mixed cited and uncited claims",
        "Authentication verifies identity [S1]. "
        "MFA eliminates every cybersecurity risk.",
        SOURCES,
        [
            ("fully_mapped", ["S1"], []),
            ("uncited", [], [])
        ]
    ),
    (
        "All four association statuses",
        "Authentication verifies identity [S1]. "
        "MFA combines independent factors [S1][S99]. "
        "MFA requires five passwords [S98]. "
        "MFA eliminates every cybersecurity risk.",
        SOURCES,
        [
            ("fully_mapped", ["S1"], []),
            ("partially_mapped", ["S1"], ["S99"]),
            ("unmapped", [], ["S98"]),
            ("uncited", [], [])
        ]
    ),
    (
        "Evidence from multiple documents",
        "Authentication verifies identity [S1]. "
        "PostgreSQL supports transactions [S3].",
        SOURCES,
        [
            ("fully_mapped", ["S1"], []),
            ("fully_mapped", ["S3"], [])
        ]
    ),
    (
        "No available sources",
        "Authentication verifies identity [S1].",
        [],
        [
            ("unmapped", [], ["S1"])
        ]
    ),
    (
        "Uncited claim without available sources",
        "Authentication verifies identity.",
        [],
        [
            ("uncited", [], [])
        ]
    ),
    (
        "Empty answer",
        "",
        SOURCES,
        []
    ),
    (
        "Empty answer and empty sources",
        "",
        [],
        []
    ),
    (
        "Whitespace-only answer",
        "  \n\t  ",
        SOURCES,
        []
    ),
    (
        "Citation-only answer",
        "[S1][S2]",
        SOURCES,
        []
    ),
    (
        "Invalid citation-only answer",
        "[S99]",
        SOURCES,
        []
    ),
    (
        "Malformed citation",
        "Authentication verifies identity [Sx].",
        SOURCES,
        [
            ("uncited", [], [])
        ]
    ),
    (
        "Mixed valid and malformed citations",
        "Authentication verifies identity [S1][Sx].",
        SOURCES,
        [
            ("fully_mapped", ["S1"], [])
        ]
    ),
    (
        "Separate-line citation",
        "Authentication verifies identity.\n[S1]",
        SOURCES,
        [
            ("fully_mapped", ["S1"], [])
        ]
    ),
    (
        "Numbered list",
        "1. Authentication verifies identity [S1].\n"
        "2. Passwords should be unique [S2].",
        SOURCES,
        [
            ("fully_mapped", ["S1"], []),
            ("fully_mapped", ["S2"], [])
        ]
    ),
    (
        "Markdown heading",
        "## Authentication\n"
        "Authentication verifies identity [S1].",
        SOURCES,
        [
            ("uncited", [], []),
            ("fully_mapped", ["S1"], [])
        ]
    ),
    (
        "Insufficient-context response",
        "The provided documents do not contain sufficient "
        "information to answer this question.",
        SOURCES,
        [
            ("uncited", [], [])
        ]
    ),
    (
        "Partial evidence answer",
        "MFA combines independent factors [S1].\n\n"
        "The documents do not contain information "
        "about India's population.",
        SOURCES,
        [
            ("fully_mapped", ["S1"], []),
            ("uncited", [], [])
        ]
    ),
    (
        "Factually unsupported but fully mapped claim",
        "MFA requires exactly five passwords [S1].",
        SOURCES,
        [
            ("fully_mapped", ["S1"], [])
        ]
    ),
    (
        "Zero and leading-zero identifiers",
        "Unsupported claim [S0][S01].",
        SOURCES,
        [
            ("unmapped", [], ["S0", "S01"])
        ]
    )
]


print("=" * 75)
print("CLAIM-TO-EVIDENCE ASSOCIATION TEST")
print("=" * 75)

passed = 0


for index, case in enumerate(TEST_CASES, start=1):

    name, answer, sources, expected = case

    print(f"\nTest {index}: {name}")

    original_sources = deepcopy(sources)

    result = map_claims_to_evidence(
        answer=answer,
        sources=sources
    )

    claims = result["claims"]

    actual = [
        (
            claim["association_status"],
            claim["valid_cited_ids"],
            claim["invalid_cited_ids"]
        )
        for claim in claims
    ]

    for claim in claims:

        print(
            f'{claim["claim_id"]}: '
            f'{claim["claim_text"]}'
        )

        print("  Status:", claim["association_status"])
        print("  Valid IDs:", claim["valid_cited_ids"])
        print("  Invalid IDs:", claim["invalid_cited_ids"])
        print("  Evidence count:", claim["evidence_count"])

    print("Claim count:", result["claim_count"])
    print("Citation coverage:", result["citation_coverage"])
    print("Evidence coverage:", result["evidence_coverage"])
    print("Full mapping coverage:", result["full_mapping_coverage"])
    print("All claims fully mapped:", result["all_claims_fully_mapped"])

    # Verify association statuses and citation IDs.

    assert actual == expected, (
        f"\nExpected: {expected}"
        f"\nActual:   {actual}"
    )

    total = len(expected)

    fully_mapped = sum(
        status == "fully_mapped"
        for status, _, _ in expected
    )

    partially_mapped = sum(
        status == "partially_mapped"
        for status, _, _ in expected
    )

    unmapped = sum(
        status == "unmapped"
        for status, _, _ in expected
    )

    uncited = sum(
        status == "uncited"
        for status, _, _ in expected
    )

    cited = total - uncited

    with_evidence = fully_mapped + partially_mapped

    without_evidence = unmapped + uncited

    # Verify aggregate counts.

    assert result["claim_count"] == total

    assert result["fully_mapped_claim_count"] == fully_mapped

    assert (
        result["partially_mapped_claim_count"]
        == partially_mapped
    )

    assert result["unmapped_claim_count"] == unmapped

    assert result["uncited_claim_count"] == uncited

    assert result["cited_claim_count"] == cited

    assert result["claims_with_evidence"] == with_evidence

    assert (
        result["claims_without_evidence"]
        == without_evidence
    )

    # Verify status conservation.

    assert (
        fully_mapped
        + partially_mapped
        + unmapped
        + uncited
    ) == total

    assert with_evidence + without_evidence == total

    # Verify coverage metrics.

    if total:

        assert result["citation_coverage"] == round(
            cited / total, 4
        )

        assert result["evidence_coverage"] == round(
            with_evidence / total, 4
        )

        assert result["full_mapping_coverage"] == round(
            fully_mapped / total, 4
        )

        assert (
            0
            <= result["full_mapping_coverage"]
            <= result["evidence_coverage"]
            <= result["citation_coverage"]
            <= 1
        )

    else:

        assert result["citation_coverage"] is None

        assert result["evidence_coverage"] is None

        assert result["full_mapping_coverage"] is None

    assert result["all_claims_fully_mapped"] == (
        total > 0 and fully_mapped == total
    )

    # Verify complete evidence metadata.

    source_lookup = {
        source["source_id"]: source
        for source in sources
    }

    for claim_index, claim in enumerate(claims, start=1):

        assert claim["claim_id"] == f"C{claim_index}"

        assert claim["evidence_count"] == len(
            claim["evidence"]
        )

        assert claim["has_evidence"] == bool(
            claim["evidence"]
        )

        assert [
            evidence["source_id"]
            for evidence in claim["evidence"]
        ] == claim["valid_cited_ids"]

        assert set(claim["valid_cited_ids"]).isdisjoint(
            claim["invalid_cited_ids"]
        )

        assert set(claim["cited_ids"]) == (
            set(claim["valid_cited_ids"])
            | set(claim["invalid_cited_ids"])
        )

        for evidence in claim["evidence"]:

            original_source = source_lookup[
                evidence["source_id"]
            ]

            expected_source = {
                **original_source,
                "page_end": original_source.get("page_end"),
            }

            assert evidence == expected_source

    # Verify original sources were not modified.

    assert sources == original_sources

    # Verify JSON compatibility.

    assert json.loads(json.dumps(result)) == result

    passed += 1

    print("Result: PASSED")


print("\n" + "=" * 75)
print("REPORT INTEGRITY TESTS")
print("=" * 75)


def test_orphan_citation():

    result = map_claims_to_evidence(
        "[S1][S2]",
        SOURCES
    )

    assert result["claim_count"] == 0
    assert result["mapped_source_count"] == 2
    assert result["associated_citation_count"] == 0
    assert result["unassociated_citation_count"] == 2
    assert result["all_citations_mapped"] is True
    assert result["all_claims_fully_mapped"] is False
    assert "unassociated_citations" in result["warnings"]


def test_malformed_citation_warning():

    result = map_claims_to_evidence(
        "Authentication verifies identity [S1][Sx].",
        SOURCES
    )

    assert result["malformed_citations"] == ["[Sx]"]
    assert "malformed_citations" in result["warnings"]
    assert result["all_claims_fully_mapped"] is True


def test_heading_metadata():

    result = map_claims_to_evidence(
        "## Authentication\n"
        "Authentication verifies identity [S1].",
        SOURCES
    )

    assert result["heading_count"] == 1
    assert result["claims"][0]["is_heading"] is True
    assert result["claims"][1]["is_heading"] is False
    assert result["headings"][0]["text"] == "Authentication"

    assert (
        "headings_require_classification"
        in result["warnings"]
    )


def test_repeated_citation_accounting():

    result = map_claims_to_evidence(
        "Authentication verifies identity [S1][S1]. "
        "MFA combines independent factors [S1].",
        SOURCES
    )

    assert result["mapped_source_count"] == 1
    assert result["associated_citation_count"] == 3
    assert result["unassociated_citation_count"] == 0
    assert result["claims"][0]["citation_count"] == 2
    assert result["claims"][0]["evidence_count"] == 1
    assert result["claims"][1]["citation_count"] == 1


def test_invalid_source_summary():

    result = map_claims_to_evidence(
        "Claim A [S1][S99]. Claim B [S98][S99].",
        SOURCES
    )

    assert result["mapped_source_count"] == 1
    assert result["unmapped_source_count"] == 2
    assert result["unmapped_source_ids"] == ["S99", "S98"]
    assert result["all_citations_mapped"] is False


INTEGRITY_TESTS = [
    ("Orphan citation reporting", test_orphan_citation),
    ("Malformed citation warning", test_malformed_citation_warning),
    ("Heading metadata preservation", test_heading_metadata),
    ("Repeated citation accounting", test_repeated_citation_accounting),
    ("Invalid source summary", test_invalid_source_summary)
]


for index, case in enumerate(INTEGRITY_TESTS, start=1):

    name, test_function = case

    print(f"\nTest {index}: {name}")

    test_function()

    passed += 1

    print("Result: PASSED")


print("\n" + "=" * 75)
print("INVALID INPUT TESTS")
print("=" * 75)


INVALID_CASES = [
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
        "None sources",
        "Claim A [S1].",
        None,
        TypeError
    ),
    (
        "Duplicate source identifiers",
        "Claim A [S1].",
        [SOURCES[0], SOURCES[0]],
        ValueError
    ),
    (
        "Missing source identifier",
        "Claim A [S1].",
        [{"content": "Evidence"}],
        KeyError
    ),
    (
        "Missing evidence metadata",
        "Claim A [S1].",
        [{"source_id": "S1", "content": "Evidence"}],
        KeyError
    )
]


for index, case in enumerate(INVALID_CASES, start=1):

    name, answer, sources, expected_error = case

    print(f"\nTest {index}: {name}")

    try:

        map_claims_to_evidence(
            answer=answer,
            sources=sources
        )

    except expected_error as error:

        print("Expected error:", error)

        passed += 1

        print("Result: PASSED")

    else:

        raise AssertionError(
            f"{name}: Expected {expected_error.__name__}"
        )


print("\n" + "=" * 75)
print("SAMPLE CLAIM-TO-EVIDENCE REPORT")
print("=" * 75)


sample_result = map_claims_to_evidence(
    answer=(
        "Authentication verifies identity [S1]. "
        "Passwords should be unique [S2]. "
        "MFA combines independent factors [S1][S99]. "
        "MFA requires five passwords [S98]. "
        "MFA eliminates every cybersecurity risk."
    ),
    sources=SOURCES
)


print(json.dumps(sample_result, indent=4))


total_tests = (
    len(TEST_CASES)
    + len(INTEGRITY_TESTS)
    + len(INVALID_CASES)
)


print("\n" + "=" * 75)
print(f"Tests passed: {passed}/{total_tests}")
print("All claim-to-evidence association tests passed.")
print("=" * 75)
