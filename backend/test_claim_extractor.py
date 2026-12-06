
import json

from app.generation.claim_extractor import (
    extract_claims,
    normalize_citation_positions
)


# Format:
# name, answer, expected_claims
#
# Each expected claim contains:
# claim_text, cited_ids, citation_count


TEST_CASES = [
    (
        "Single claim with citation before punctuation",
        "Authentication verifies identity [S1].",
        [
            ("Authentication verifies identity.", ["S1"], 1)
        ]
    ),
    (
        "Single claim with citation after punctuation",
        "Authentication verifies identity. [S1]",
        [
            ("Authentication verifies identity.", ["S1"], 1)
        ]
    ),
    (
        "Multiple claims with citations",
        "Authentication verifies identity. [S1] "
        "Passwords should be unique. [S2]",
        [
            ("Authentication verifies identity.", ["S1"], 1),
            ("Passwords should be unique.", ["S2"], 1)
        ]
    ),
    (
        "Multiple citations before punctuation",
        "Authentication verifies identity [S1][S2].",
        [
            (
                "Authentication verifies identity.",
                ["S1", "S2"],
                2
            )
        ]
    ),
    (
        "Multiple citations after punctuation",
        "Authentication verifies identity. [S1] [S2]",
        [
            (
                "Authentication verifies identity.",
                ["S1", "S2"],
                2
            )
        ]
    ),
    (
        "Repeated citations within a claim",
        "Authentication verifies identity [S1][S1].",
        [
            ("Authentication verifies identity.", ["S1"], 2)
        ]
    ),
    (
        "Preserve citation order",
        "Combined evidence [S3][S1][S2].",
        [
            ("Combined evidence.", ["S3", "S1", "S2"], 3)
        ]
    ),
    (
        "Single uncited claim",
        "Authentication verifies identity.",
        [
            ("Authentication verifies identity.", [], 0)
        ]
    ),
    (
        "Mixed cited and uncited claims",
        "Authentication verifies identity. [S1] "
        "MFA eliminates all cybersecurity risks.",
        [
            ("Authentication verifies identity.", ["S1"], 1),
            ("MFA eliminates all cybersecurity risks.", [], 0)
        ]
    ),
    (
        "Uncited claim before cited claim",
        "Passwords should be unique. "
        "Authentication verifies identity [S1].",
        [
            ("Passwords should be unique.", [], 0),
            ("Authentication verifies identity.", ["S1"], 1)
        ]
    ),
    (
        "Multiline answer",
        "Authentication verifies identity. [S1]\n"
        "Passwords should be unique. [S2]\n"
        "PostgreSQL supports transactions. [S3]",
        [
            ("Authentication verifies identity.", ["S1"], 1),
            ("Passwords should be unique.", ["S2"], 1),
            ("PostgreSQL supports transactions.", ["S3"], 1)
        ]
    ),
    (
        "Multiple paragraphs",
        "Authentication verifies identity [S1].\n\n"
        "Passwords should be unique [S2].",
        [
            ("Authentication verifies identity.", ["S1"], 1),
            ("Passwords should be unique.", ["S2"], 1)
        ]
    ),
    (
        "Bullet list",
        "- Authentication verifies identity [S1].\n"
        "- Passwords should be unique [S2].",
        [
            ("Authentication verifies identity.", ["S1"], 1),
            ("Passwords should be unique.", ["S2"], 1)
        ]
    ),
    (
        "Asterisk bullet list",
        "* Authentication verifies identity [S1].\n"
        "* Passwords should be unique [S2].",
        [
            ("Authentication verifies identity.", ["S1"], 1),
            ("Passwords should be unique.", ["S2"], 1)
        ]
    ),
    (
        "Unicode bullet list",
        "• Authentication verifies identity [S1].\n"
        "• Passwords should be unique [S2].",
        [
            ("Authentication verifies identity.", ["S1"], 1),
            ("Passwords should be unique.", ["S2"], 1)
        ]
    ),
    (
        "Question punctuation",
        "What is authentication? [S1]",
        [
            ("What is authentication?", ["S1"], 1)
        ]
    ),
    (
        "Exclamation punctuation",
        "Protect your credentials! [S1]",
        [
            ("Protect your credentials!", ["S1"], 1)
        ]
    ),
    (
        "Claim without ending punctuation",
        "Authentication verifies identity [S1]",
        [
            ("Authentication verifies identity", ["S1"], 1)
        ]
    ),
    (
        "Decimal number preservation",
        "The similarity score is 0.85 [S1].",
        [
            ("The similarity score is 0.85.", ["S1"], 1)
        ]
    ),
    (
        "Multi-digit source identifiers",
        "Combined evidence [S10][S20].",
        [
            ("Combined evidence.", ["S10", "S20"], 2)
        ]
    ),
    (
        "Nonexistent citation identifier",
        "Unsupported claim [S99].",
        [
            ("Unsupported claim.", ["S99"], 1)
        ]
    ),
    (
        "Zero and leading-zero identifiers",
        "Unsupported claim [S0][S01].",
        [
            ("Unsupported claim.", ["S0", "S01"], 2)
        ]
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
        "Citation-only answer",
        "[S1] [S2]",
        []
    ),
    (
        "Punctuation-only answer",
        "... !!! ???",
        []
    ),
    (
        "Insufficient-context response",
        "The provided documents do not contain sufficient "
        "information to answer this question.",
        [
            (
                "The provided documents do not contain sufficient "
                "information to answer this question.",
                [],
                0
            )
        ]
    ),
    (
        "Partial evidence answer",
        "MFA combines independent factors. [S1]\n\n"
        "The documents do not contain information "
        "about India's population.",
        [
            ("MFA combines independent factors.", ["S1"], 1),
            (
                "The documents do not contain information "
                "about India's population.",
                [],
                0
            )
        ]
    ),
    (
        "Extra whitespace",
        "Authentication   verifies   identity   [S1]   .",
        [
            ("Authentication verifies identity.", ["S1"], 1)
        ]
    ),
    (
        "Compound sentence",
        "Authentication verifies identity and authorization "
        "determines access permissions [S1].",
        [
            (
                "Authentication verifies identity and authorization "
                "determines access permissions.",
                ["S1"],
                1
            )
        ]
    )
]


print("=" * 75)
print("CLAIM EXTRACTION TEST")
print("=" * 75)


passed = 0


for index, case in enumerate(TEST_CASES, start=1):

    name, answer, expected_claims = case

    print(f"\nTest {index}: {name}")

    result = extract_claims(answer)

    claims = result["claims"]

    actual_claims = [
        (
            claim["claim_text"],
            claim["cited_ids"],
            claim["citation_count"]
        )
        for claim in claims
    ]

    for claim in claims:

        print(
            f'{claim["claim_id"]}: '
            f'{claim["claim_text"]}'
        )

        print("  Citations:", claim["cited_ids"])
        print("  Citation count:", claim["citation_count"])

    print("Total claims:  ", result["claim_count"])
    print("Cited claims:  ", result["cited_claim_count"])
    print("Uncited claims:", result["uncited_claim_count"])

    assert actual_claims == expected_claims, (
        f"\nExpected: {expected_claims}"
        f"\nActual:   {actual_claims}"
    )

    assert result["claim_count"] == len(expected_claims)

    expected_cited_count = sum(
        bool(citations)
        for _, citations, _ in expected_claims
    )

    assert result["cited_claim_count"] == (
        expected_cited_count
    )

    assert result["uncited_claim_count"] == (
        len(expected_claims) - expected_cited_count
    )

    assert result["claim_count"] == (
        result["cited_claim_count"]
        + result["uncited_claim_count"]
    )

    for claim_index, claim in enumerate(claims, start=1):

        assert claim["claim_id"] == f"C{claim_index}"

        assert claim["has_citations"] == bool(
            claim["cited_ids"]
        )

        assert claim["original_text"]

    # Verify JSON compatibility

    assert json.loads(json.dumps(result)) == result

    passed += 1

    print("Result: PASSED")


print("\n" + "=" * 75)
print("CITATION POSITION NORMALIZATION TESTS")
print("=" * 75)


NORMALIZATION_CASES = [
    (
        "Citation after punctuation",
        "Claim A. [S1]",
        "Claim A [S1]."
    ),
    (
        "Citation before punctuation",
        "Claim A [S1].",
        "Claim A [S1]."
    ),
    (
        "Multiple trailing citations",
        "Claim A. [S1] [S2]",
        "Claim A [S1] [S2]."
    ),
    (
        "Multiple sentences",
        "Claim A. [S1] Claim B. [S2]",
        "Claim A [S1]. Claim B [S2]."
    ),
    (
        "Uncited sentence",
        "Claim A.",
        "Claim A."
    )
]


for index, case in enumerate(
    NORMALIZATION_CASES,
    start=1
):

    name, answer, expected = case

    print(f"\nTest {index}: {name}")

    actual = normalize_citation_positions(answer)

    print("Original:  ", answer)
    print("Normalized:", actual)

    assert actual == expected

    passed += 1

    print("Result: PASSED")


print("\n" + "=" * 75)
print("INVALID INPUT TESTS")
print("=" * 75)


INVALID_CASES = [
    ("None answer", None),
    ("Integer answer", 123),
    ("Float answer", 1.5),
    ("List answer", ["Claim A"]),
    ("Dictionary answer", {"answer": "Claim A"})
]


for index, case in enumerate(INVALID_CASES, start=1):

    name, answer = case

    print(f"\nTest {index}: {name}")

    try:
        extract_claims(answer)

    except TypeError as error:

        print("Expected error:", error)

        passed += 1

        print("Result: PASSED")

    else:

        raise AssertionError(
            f"{name}: Expected TypeError"
        )


print("\n" + "=" * 75)
print("KNOWN LIMITATION DIAGNOSTICS")
print("=" * 75)


DIAGNOSTIC_CASES = [
    (
        "Numbered list",
        "1. Authentication verifies identity [S1].\n"
        "2. Passwords should be unique [S2]."
    ),
    (
        "Abbreviation",
        "Use strong credentials, e.g. unique passwords [S1]."
    ),
    (
        "Markdown heading",
        "## Authentication\n"
        "Authentication verifies identity [S1]."
    ),
    (
        "Malformed citation",
        "Authentication verifies identity [Sx]."
    ),
    (
        "Citation on separate line",
        "Authentication verifies identity.\n[S1]"
    ),
    (
        "Multiple facts in one sentence",
        "MFA combines independent factors and "
        "eliminates every cybersecurity risk [S1]."
    )
]


for index, case in enumerate(
    DIAGNOSTIC_CASES,
    start=1
):

    name, answer = case

    print(f"\nDiagnostic {index}: {name}")

    result = extract_claims(answer)

    print(json.dumps(result, indent=4))


print("\n" + "=" * 75)
print("SAMPLE CLAIM EXTRACTION REPORT")
print("=" * 75)


sample_result = extract_claims(
    "Authentication verifies identity. [S1] "
    "MFA combines independent factors. [S1][S2] "
    "MFA eliminates all cybersecurity risks."
)


print(json.dumps(sample_result, indent=4))


total_tests = (
    len(TEST_CASES)
    + len(NORMALIZATION_CASES)
    + len(INVALID_CASES)
)


print("\n" + "=" * 75)
print(f"Tests passed: {passed}/{total_tests}")
print(
    f"Diagnostic cases executed: "
    f"{len(DIAGNOSTIC_CASES)}"
)
print("All claim extraction tests passed.")
print("=" * 75)
