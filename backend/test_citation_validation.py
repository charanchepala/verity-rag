
import json

from app.generation.citation_validator import (
    validate_citations
)


SOURCES = [
    {"source_id": "S1"},
    {"source_id": "S2"},
    {"source_id": "S3"}
]


FALLBACK_RESPONSE = (
    "The provided documents do not contain sufficient "
    "information to answer this question."
)


# Format:
# name, answer, sources, status,
# expected_passed, expected_errors, expected_warnings

TEST_CASES = [
    (
        "Generated answer with valid citation",
        "Authentication verifies identity. [S1]",
        SOURCES,
        "generated",
        True,
        [],
        []
    ),
    (
        "Generated answer with multiple valid citations",
        "Claim A [S1]. Claim B [S2].",
        SOURCES,
        "generated",
        True,
        [],
        []
    ),
    (
        "Generated answer with invalid citation",
        "Unsupported claim [S99].",
        SOURCES,
        "generated",
        False,
        ["invalid_source_ids"],
        []
    ),
    (
        "Mixed valid and invalid citations",
        "Claim A [S1]. Claim B [S99].",
        SOURCES,
        "generated",
        False,
        ["invalid_source_ids"],
        []
    ),
    (
        "Generated answer without citations",
        "Authentication verifies identity.",
        SOURCES,
        "generated",
        False,
        ["missing_required_citations"],
        []
    ),
    (
        "Generated empty answer",
        "",
        SOURCES,
        "generated",
        False,
        ["missing_required_citations"],
        []
    ),
    (
        "Insufficient context with available sources",
        FALLBACK_RESPONSE,
        SOURCES,
        "insufficient_context",
        True,
        [],
        []
    ),
    (
        "Insufficient context without sources",
        FALLBACK_RESPONSE,
        [],
        "insufficient_context",
        True,
        [],
        []
    ),
    (
        "Insufficient context with valid citation",
        FALLBACK_RESPONSE + " [S1]",
        SOURCES,
        "insufficient_context",
        True,
        [],
        ["unexpected_citations_in_fallback"]
    ),
    (
        "Insufficient context with invalid citation",
        FALLBACK_RESPONSE + " [S99]",
        SOURCES,
        "insufficient_context",
        False,
        ["invalid_source_ids"],
        ["unexpected_citations_in_fallback"]
    ),
    (
        "Incomplete answer with valid citation",
        "Authentication verifies identity. [S1]",
        SOURCES,
        "incomplete",
        True,
        [],
        ["incomplete_answer"]
    ),
    (
        "Incomplete answer without citations",
        "Authentication is a process that...",
        SOURCES,
        "incomplete",
        False,
        ["missing_required_citations"],
        ["incomplete_answer"]
    ),
    (
        "Incomplete answer with invalid citation",
        "Authentication verifies identity. [S99]",
        SOURCES,
        "incomplete",
        False,
        ["invalid_source_ids"],
        ["incomplete_answer"]
    ),
    (
        "Repeated valid citations",
        "Claim A [S1]. Claim B [S1].",
        SOURCES,
        "generated",
        True,
        [],
        []
    ),
    (
        "Citations without available sources",
        "Unsupported claim [S1].",
        [],
        "generated",
        False,
        ["invalid_source_ids"],
        []
    ),
    (
        "Malformed citations only",
        "Invalid references [Sx] [S-1].",
        SOURCES,
        "generated",
        False,
        ["missing_required_citations"],
        []
    ),
    (
        "Partial evidence answer",
        "MFA combines independent factors. [S1]\n"
        "The documents do not contain information "
        "about India's population.",
        SOURCES,
        "generated",
        True,
        [],
        []
    ),
    (
        "Non-consecutive source identifiers",
        "Claim A [S1]. Claim B [S3].",
        [
            {"source_id": "S1"},
            {"source_id": "S3"}
        ],
        "generated",
        True,
        [],
        []
    ),
    (
        "Zero and leading-zero identifiers",
        "Invalid references [S0] [S01].",
        SOURCES,
        "generated",
        False,
        ["invalid_source_ids"],
        []
    ),
    (
        "Mixed valid and malformed citations",
        "Claim A [S1]. Claim B [Sx].",
        SOURCES,
        "generated",
        True,
        [],
        []
    )
]


print("=" * 75)
print("COMBINED CITATION VALIDATION TEST")
print("=" * 75)


passed = 0


for index, case in enumerate(TEST_CASES, start=1):

    (
        name,
        answer,
        sources,
        status,
        expected_passed,
        expected_errors,
        expected_warnings
    ) = case

    print(f"\nTest {index}: {name}")

    result = validate_citations(
        answer=answer,
        sources=sources,
        status=status
    )

    print("Answer status: ", result["answer_status"])
    print("Cited IDs:     ", result["cited_ids"])
    print("Valid IDs:     ", result["valid_ids"])
    print("Invalid IDs:   ", result["invalid_ids"])
    print("Missing:       ", result["missing_citations"])
    print("Errors:        ", result["errors"])
    print("Warnings:      ", result["warnings"])
    print(
        "Validation:    ",
        result["citation_validation_passed"]
    )

    assert result["answer_status"] == status

    assert (
        result["citation_validation_passed"]
        == expected_passed
    )

    assert result["errors"] == expected_errors

    assert result["warnings"] == expected_warnings

    # Internal report consistency

    assert result["citation_count"] == len(
        result["cited_ids"]
    )

    assert result["unique_citation_count"] == len(
        result["unique_cited_ids"]
    )

    assert result["valid_citation_count"] == len(
        result["valid_ids"]
    )

    assert result["invalid_citation_count"] == len(
        result["invalid_ids"]
    )

    assert result["unique_citation_count"] == (
        result["valid_citation_count"]
        + result["invalid_citation_count"]
    )

    assert result["citation_validation_passed"] == (
        result["citation_presence_valid"]
        and result["all_citations_valid"]
    )

    assert result["has_citations"] == (
        result["citation_count"] > 0
    )

    assert result["missing_citations"] == (
        result["citation_required"]
        and not result["has_citations"]
    )

    # Verify JSON serialization and round-trip consistency

    serialized_report = json.dumps(result)

    restored_report = json.loads(serialized_report)

    assert restored_report == result

    passed += 1

    print("Result: PASSED")


print("\n" + "=" * 75)
print("INVALID INPUT TESTS")
print("=" * 75)


INVALID_CASES = [
    ("Unsupported status", "Answer", "unknown", ValueError),
    ("None status", "Answer", None, TypeError),
    ("Integer status", "Answer", 123, TypeError),
    ("None answer", None, "generated", TypeError),
    ("Integer answer", 123, "generated", TypeError)
]


for index, case in enumerate(INVALID_CASES, start=1):

    name, answer, status, expected_error = case

    print(f"\nTest {index}: {name}")

    try:
        validate_citations(
            answer=answer,
            sources=SOURCES,
            status=status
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
print("SAMPLE STRUCTURED VALIDATION REPORT")
print("=" * 75)


sample_report = validate_citations(
    answer="Claim A [S1]. Claim B [S99].",
    sources=SOURCES,
    status="generated"
)


print(json.dumps(sample_report, indent=4))


total_tests = len(TEST_CASES) + len(INVALID_CASES)


print("\n" + "=" * 75)
print(f"Tests passed: {passed}/{total_tests}")
print("All combined citation validation tests passed.")
print("=" * 75)
