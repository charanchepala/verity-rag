
from app.generation.citation_validator import (
    validate_citation_presence
)


FALLBACK_RESPONSE = (
    "The provided documents do not contain sufficient "
    "information to answer this question."
)


# Format:
# name, answer, status, required, count, missing

TEST_CASES = [
    (
        "Generated answer with single citation",
        "Authentication verifies identity. [S1]",
        "generated",
        True, 1, False
    ),
    (
        "Generated answer with multiple citations",
        "Claim A [S1]. Claim B [S2].",
        "generated",
        True, 2, False
    ),
    (
        "Generated answer without citations",
        "Authentication verifies identity.",
        "generated",
        True, 0, True
    ),
    (
        "Generated empty answer",
        "",
        "generated",
        True, 0, True
    ),
    (
        "Generated whitespace-only answer",
        "   \n\t  ",
        "generated",
        True, 0, True
    ),
    (
        "Insufficient context without citations",
        FALLBACK_RESPONSE,
        "insufficient_context",
        False, 0, False
    ),
    (
        "Insufficient context with citation",
        FALLBACK_RESPONSE + " [S1]",
        "insufficient_context",
        False, 1, False
    ),
    (
        "Incomplete answer with citation",
        "Authentication verifies identity. [S1]",
        "incomplete",
        True, 1, False
    ),
    (
        "Incomplete answer without citations",
        "Authentication is a process that...",
        "incomplete",
        True, 0, True
    ),
    (
        "Malformed citations",
        "Claim with invalid references [Sx] [S-1].",
        "generated",
        True, 0, True
    ),
    (
        "Non-normalized citations",
        "Authentication verifies identity. 【S1】",
        "generated",
        True, 0, True
    ),
    (
        "Nonexistent source identifier",
        "Unsupported claim [S99].",
        "generated",
        True, 1, False
    ),
    (
        "Repeated citations",
        "Claim A [S1]. Claim B [S1].",
        "generated",
        True, 2, False
    ),
    (
        "Mixed valid and malformed citations",
        "Claim A [S1]. Claim B [Sx].",
        "generated",
        True, 1, False
    ),
    (
        "Partial evidence answer",
        "MFA combines independent factors. [S1]\n"
        "The documents do not contain information "
        "about India's population.",
        "generated",
        True, 1, False
    )
]


print("=" * 75)
print("CITATION PRESENCE VALIDATION TEST")
print("=" * 75)


passed = 0


for index, case in enumerate(TEST_CASES, start=1):

    (
        name,
        answer,
        status,
        required,
        count,
        missing
    ) = case

    print(f"\nTest {index}: {name}")

    result = validate_citation_presence(
        answer=answer,
        status=status
    )

    print("Answer status:     ", result["answer_status"])
    print("Citation required: ", result["citation_required"])
    print("Has citations:     ", result["has_citations"])
    print("Citation count:    ", result["citation_count"])
    print("Missing citations: ", result["missing_citations"])
    print("Presence valid:    ", result["citation_presence_valid"])

    assert result["answer_status"] == status

    assert result["citation_required"] == required

    assert result["citation_count"] == count

    assert result["has_citations"] == (count > 0)

    assert result["missing_citations"] == missing

    assert result["citation_presence_valid"] == (
        not missing
    )

    passed += 1

    print("Result: PASSED")


print("\n" + "=" * 75)
print("INVALID INPUT TESTS")
print("=" * 75)


INVALID_CASES = [
    ("Unsupported status", "Answer", "unknown", ValueError),
    ("Empty status", "Answer", "", ValueError),
    ("Whitespace status", "Answer", "   ", ValueError),
    ("Incorrect status casing", "Answer", "Generated", ValueError),
    ("None status", "Answer", None, TypeError),
    ("Integer status", "Answer", 123, TypeError),
    ("List status", "Answer", ["generated"], TypeError),
    ("None answer", None, "generated", TypeError),
    ("Integer answer", 123, "generated", TypeError),
    ("List answer", ["S1"], "generated", TypeError)
]


for index, case in enumerate(INVALID_CASES, start=1):

    name, answer, status, expected_error = case

    print(f"\nTest {index}: {name}")

    try:
        validate_citation_presence(
            answer=answer,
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


total_tests = len(TEST_CASES) + len(INVALID_CASES)


print("\n" + "=" * 75)
print(f"Tests passed: {passed}/{total_tests}")
print("All citation presence validation tests passed.")
print("=" * 75)
