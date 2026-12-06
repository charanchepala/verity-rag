
import json

from app.generation.claim_extractor import extract_claims
from app.generation.citation_validator import extract_citations


TEST_CASES = [
    (
        "Numbered list with periods",
        "1. Authentication verifies identity [S1].\n"
        "2. Passwords should be unique [S2].",
        [
            ("Authentication verifies identity.", ["S1"]),
            ("Passwords should be unique.", ["S2"])
        ],
        0, [], 0, []
    ),
    (
        "Numbered list with parentheses",
        "1) Authentication verifies identity [S1].\n"
        "2) Passwords should be unique [S2].",
        [
            ("Authentication verifies identity.", ["S1"]),
            ("Passwords should be unique.", ["S2"])
        ],
        0, [], 0, []
    ),
    (
        "Indented numbered list",
        "    1. Authentication verifies identity [S1].\n"
        "    2. Passwords should be unique [S2].",
        [
            ("Authentication verifies identity.", ["S1"]),
            ("Passwords should be unique.", ["S2"])
        ],
        0, [], 0, []
    ),
    (
        "Abbreviation e.g.",
        "Use strong credentials, e.g. unique passwords [S1].",
        [
            ("Use strong credentials, e.g. unique passwords.", ["S1"])
        ],
        0, [], 0, []
    ),
    (
        "Abbreviation i.e.",
        "MFA requires independent factors, i.e. different "
        "authentication factor types [S1].",
        [
            (
                "MFA requires independent factors, i.e. different "
                "authentication factor types.",
                ["S1"]
            )
        ],
        0, [], 0, []
    ),
    (
        "Abbreviation Dr.",
        "Dr. Smith recommends unique passwords [S1].",
        [
            ("Dr. Smith recommends unique passwords.", ["S1"])
        ],
        0, [], 0, []
    ),
    (
        "Multiple abbreviations",
        "Dr. Smith recommends strong credentials, "
        "e.g. unique passwords [S1].",
        [
            (
                "Dr. Smith recommends strong credentials, "
                "e.g. unique passwords.",
                ["S1"]
            )
        ],
        0, [], 0, []
    ),
    (
        "Abbreviation followed by another sentence",
        "Use strong credentials, e.g. unique passwords [S1]. "
        "MFA combines independent factors [S2].",
        [
            ("Use strong credentials, e.g. unique passwords.", ["S1"]),
            ("MFA combines independent factors.", ["S2"])
        ],
        0, [], 0, []
    ),
    (
        "Markdown topic heading",
        "## Authentication\n"
        "Authentication verifies identity [S1].",
        [
            ("Authentication", []),
            ("Authentication verifies identity.", ["S1"])
        ],
        1, [], 0,
        ["headings_require_classification"]
    ),
    (
        "Multiple Markdown headings",
        "# Authentication\n"
        "Authentication verifies identity [S1].\n"
        "## Password management\n"
        "Passwords should be unique [S2].",
        [
            ("Authentication", []),
            ("Authentication verifies identity.", ["S1"]),
            ("Password management", []),
            ("Passwords should be unique.", ["S2"])
        ],
        2, [], 0,
        ["headings_require_classification"]
    ),
    (
        "Factual assertion inside heading",
        "## MFA eliminates every cybersecurity risk",
        [
            ("MFA eliminates every cybersecurity risk", [])
        ],
        1, [], 0,
        ["headings_require_classification"]
    ),
    (
        "Heading with citation",
        "## Authentication verifies identity [S1]",
        [
            ("Authentication verifies identity", ["S1"])
        ],
        1, [], 0,
        ["headings_require_classification"]
    ),
    (
        "Malformed citation",
        "Authentication verifies identity [Sx].",
        [
            ("Authentication verifies identity [Sx].", [])
        ],
        0, ["[Sx]"], 0,
        ["malformed_citations"]
    ),
    (
        "Multiple malformed citations",
        "Authentication verifies identity [Sx][S-1].",
        [
            ("Authentication verifies identity [Sx][S-1].", [])
        ],
        0, ["[Sx]", "[S-1]"], 0,
        ["malformed_citations"]
    ),
    (
        "Mixed valid and malformed citations",
        "Authentication verifies identity [S1][Sx].",
        [
            ("Authentication verifies identity [Sx].", ["S1"])
        ],
        0, ["[Sx]"], 0,
        ["malformed_citations"]
    ),
    (
        "Repeated malformed citations",
        "Claim A [Sx]. Claim B [Sx].",
        [
            ("Claim A [Sx].", []),
            ("Claim B [Sx].", [])
        ],
        0, ["[Sx]"], 0,
        ["malformed_citations"]
    ),
    (
        "Separate-line citation after punctuation",
        "Authentication verifies identity.\n[S1]",
        [
            ("Authentication verifies identity.", ["S1"])
        ],
        0, [], 0, []
    ),
    (
        "Separate-line citation without punctuation",
        "Authentication verifies identity\n[S1]",
        [
            ("Authentication verifies identity", ["S1"])
        ],
        0, [], 0, []
    ),
    (
        "Multiple citations on separate line",
        "Authentication verifies identity.\n[S1] [S2]",
        [
            ("Authentication verifies identity.", ["S1", "S2"])
        ],
        0, [], 0, []
    ),
    (
        "Consecutive citation-only lines",
        "Authentication verifies identity.\n[S1]\n[S2]",
        [
            ("Authentication verifies identity.", ["S1", "S2"])
        ],
        0, [], 0, []
    ),
    (
        "Separate-line citations for multiple claims",
        "Authentication verifies identity.\n[S1]\n"
        "Passwords should be unique.\n[S2]",
        [
            ("Authentication verifies identity.", ["S1"]),
            ("Passwords should be unique.", ["S2"])
        ],
        0, [], 0, []
    ),
    (
        "Citation-only answer",
        "[S1] [S2]",
        [],
        0, [], 2,
        ["unassociated_citations"]
    ),
    (
        "Orphan citation before a claim",
        "[S99]\nAuthentication verifies identity [S1].",
        [
            ("Authentication verifies identity.", ["S1"])
        ],
        0, [], 1,
        ["unassociated_citations"]
    ),
    (
        "Citation separated by blank paragraph",
        "Authentication verifies identity.\n\n[S1]",
        [
            ("Authentication verifies identity.", [])
        ],
        0, [], 1,
        ["unassociated_citations"]
    ),
    (
        "Compound factual sentence preservation",
        "MFA combines independent factors and eliminates "
        "every cybersecurity risk [S1].",
        [
            (
                "MFA combines independent factors and eliminates "
                "every cybersecurity risk.",
                ["S1"]
            )
        ],
        0, [], 0, []
    ),
    (
        "Repeated valid citation accounting",
        "Authentication verifies identity [S1][S1].",
        [
            ("Authentication verifies identity.", ["S1"])
        ],
        0, [], 0, []
    ),
    (
        "Empty answer",
        "",
        [],
        0, [], 0, []
    ),
    (
        "Combined heading and malformed citation warnings",
        "## Authentication\n"
        "Authentication verifies identity [Sx].",
        [
            ("Authentication", []),
            ("Authentication verifies identity [Sx].", [])
        ],
        1, ["[Sx]"], 0,
        [
            "malformed_citations",
            "headings_require_classification"
        ]
    ),
    (
        "Combined malformed and orphan citations",
        "[S99]\nAuthentication verifies identity [Sx].",
        [
            ("Authentication verifies identity [Sx].", [])
        ],
        0, ["[Sx]"], 1,
        [
            "malformed_citations",
            "unassociated_citations"
        ]
    ),
    (
        "Combined formatting and citation handling",
        "## Account security\n"
        "1. Use strong credentials, e.g. unique passwords.\n"
        "[S1]\n"
        "2. MFA combines independent factors [S2].",
        [
            ("Account security", []),
            ("Use strong credentials, e.g. unique passwords.", ["S1"]),
            ("MFA combines independent factors.", ["S2"])
        ],
        1, [], 0,
        ["headings_require_classification"]
    )
]


print("=" * 75)
print("CLAIM EXTRACTOR REGRESSION TEST")
print("=" * 75)

passed = 0


for index, case in enumerate(TEST_CASES, start=1):

    (
        name,
        answer,
        expected_claims,
        expected_heading_count,
        expected_malformed,
        expected_unassociated,
        expected_warnings
    ) = case

    print(f"\nTest {index}: {name}")

    result = extract_claims(answer)

    claims = result["claims"]

    actual_claims = [
        (
            claim["claim_text"],
            claim["cited_ids"]
        )
        for claim in claims
    ]

    for claim in claims:

        print(
            f'{claim["claim_id"]}: '
            f'{claim["claim_text"]}'
        )

        print("  Citations:", claim["cited_ids"])
        print("  Is heading:", claim["is_heading"])

    print("Claim count:", result["claim_count"])
    print("Heading count:", result["heading_count"])
    print("Malformed:", result["malformed_citations"])
    print("Associated:", result["associated_citation_count"])
    print("Unassociated:", result["unassociated_citation_count"])
    print("Warnings:", result["warnings"])

    # Verify claim extraction and citation association.

    assert actual_claims == expected_claims, (
        f"\nExpected: {expected_claims}"
        f"\nActual:   {actual_claims}"
    )

    assert result["claim_count"] == len(expected_claims)

    assert result["heading_count"] == expected_heading_count

    assert result["malformed_citations"] == expected_malformed

    assert result["unassociated_citation_count"] == (
        expected_unassociated
    )

    assert result["warnings"] == expected_warnings

    # Verify citation accounting.

    original_citation_count = len(
        extract_citations(answer)
    )

    assert (
        result["associated_citation_count"]
        + result["unassociated_citation_count"]
    ) == original_citation_count

    assert result["associated_citation_count"] == sum(
        claim["citation_count"]
        for claim in claims
    )

    assert result["unassociated_citation_count"] >= 0

    # Verify heading classification.

    heading_claims = [
        claim
        for claim in claims
        if claim["is_heading"]
    ]

    assert len(heading_claims) == expected_heading_count

    assert len(result["headings"]) == expected_heading_count

    for heading, claim in zip(
        result["headings"],
        heading_claims
    ):

        assert heading["text"] == claim["claim_text"]

        assert heading["original_text"] == (
            claim["original_text"]
        )

        assert heading["cited_ids"] == claim["cited_ids"]

    # Verify claim identifiers and citation counts.

    for claim_index, claim in enumerate(claims, start=1):

        assert claim["claim_id"] == f"C{claim_index}"

        assert claim["has_citations"] == bool(
            claim["cited_ids"]
        )

        assert claim["citation_count"] >= len(
            claim["cited_ids"]
        )

    assert result["cited_claim_count"] == sum(
        bool(citations)
        for _, citations in expected_claims
    )

    assert (
        result["cited_claim_count"]
        + result["uncited_claim_count"]
    ) == result["claim_count"]

    # Verify JSON compatibility.

    assert json.loads(json.dumps(result)) == result

    passed += 1

    print("Result: PASSED")


print("\n" + "=" * 75)
print(f"Tests passed: {passed}/{len(TEST_CASES)}")
print("All claim extractor regression tests passed.")
print("=" * 75)
