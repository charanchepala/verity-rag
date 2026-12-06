
from app.generation.citation_validator import extract_citations


TEST_CASES = [
    (
        "Single citation",
        "Authentication verifies identity. [S1]",
        ["S1"]
    ),
    (
        "Multiple citations",
        "Authentication [S1] and encryption [S2].",
        ["S1", "S2"]
    ),
    (
        "Repeated citations",
        "Claim A [S1]. Claim B [S1].",
        ["S1", "S1"]
    ),
    (
        "Preserve citation order",
        "Claim A [S3]. Claim B [S1]. Claim C [S2].",
        ["S3", "S1", "S2"]
    ),
    (
        "Adjacent citations",
        "Multiple sources support this claim. [S1][S2]",
        ["S1", "S2"]
    ),
    (
        "Multi-digit source identifiers",
        "Evidence from several sources. [S10] [S125]",
        ["S10", "S125"]
    ),
    (
        "No citations",
        "Authentication verifies identity.",
        []
    ),
    (
        "Empty answer",
        "",
        []
    ),
    (
        "Whitespace-only answer",
        "   \n\t  ",
        []
    ),
    (
        "Malformed citations",
        "Invalid references: [S] [Sx] [S-1] [1] [S1",
        []
    ),
    (
        "Mixed valid and malformed citations",
        "Valid [S1], invalid [Sx], valid [S3].",
        ["S1", "S3"]
    ),
    (
        "Multiline answer",
        "First paragraph. [S1]\n\nSecond paragraph. [S2]",
        ["S1", "S2"]
    ),
    (
        "Non-normalized citations",
        "Alternative formats: 【S1】 [s2] [ S3 ]",
        []
    ),
    (
        "Nonexistent source identifier",
        "A claim with an unknown source. [S99]",
        ["S99"]
    ),
    (
        "Zero and leading-zero identifiers",
        "References: [S0] [S01]",
        ["S0", "S01"]
    )
]


print("=" * 75)
print("CITATION EXTRACTION TEST")
print("=" * 75)


passed = 0


for index, (name, answer, expected) in enumerate(
    TEST_CASES,
    start=1
):

    actual = extract_citations(answer)

    print(f"\nTest {index}: {name}")
    print("Expected:", expected)
    print("Actual:  ", actual)

    assert actual == expected, (
        f"{name} failed: expected {expected}, "
        f"received {actual}"
    )

    passed += 1

    print("Result: PASSED")


print("\n" + "=" * 75)
print("INVALID INPUT TYPE TESTS")
print("=" * 75)


INVALID_INPUTS = [
    None,
    123,
    3.14,
    ["S1"],
    {"answer": "[S1]"}
]


for index, invalid_input in enumerate(
    INVALID_INPUTS,
    start=1
):

    print(f"\nTest {index}: {type(invalid_input).__name__}")

    try:
        extract_citations(invalid_input)

    except TypeError as error:
        print("Expected error:", error)
        print("Result: PASSED")

        passed += 1

    else:
        raise AssertionError(
            "Expected TypeError for invalid input."
        )


total_tests = len(TEST_CASES) + len(INVALID_INPUTS)


print("\n" + "=" * 75)
print(f"Tests passed: {passed}/{total_tests}")
print("All citation extraction tests passed.")
print("=" * 75)
