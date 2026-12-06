
import json
from copy import deepcopy

from app.generation.grounding_response_parser import (
    GROUNDING_STATUSES,
    GroundingResponseError,
    parse_grounding_response
)


def create_claim(claim_id, source_ids):

    return {
        "claim_id": claim_id,
        "claim_text": f"Example claim {claim_id}",
        "is_heading": False,
        "evidence": [
            {
                "source_id": source_id,
                "content": f"Example evidence {source_id}"
            }
            for source_id in source_ids
        ]
    }


def create_assessment(
    claim_id="C1",
    status="supported",
    supporting=None,
    contradicting=None,
    reasoning="Evidence assessment explanation."
):

    return {
        "claim_id": claim_id,
        "grounding_status": status,
        "reasoning": reasoning,
        "supporting_source_ids": (
            supporting if supporting is not None else []
        ),
        "contradicting_source_ids": (
            contradicting if contradicting is not None else []
        )
    }


def serialize(*assessments):

    return json.dumps({
        "assessments": list(assessments)
    })


CLAIMS = [
    create_claim("C1", ["S1", "S2"]),
    create_claim("C2", ["S3"]),
    create_claim("C3", [])
]

SINGLE_CLAIM = [CLAIMS[0]]

VALID_ASSESSMENT = create_assessment(
    supporting=["S1"]
)

VALID_RESPONSE = serialize(VALID_ASSESSMENT)


print("=" * 75)
print("GROUNDING RESPONSE PARSER TEST")
print("=" * 75)

passed = 0


# ==========================================================
# SECTION 1: VALID RESPONSES
# ==========================================================

VALID_CASES = [
    (
        "Supported claim",
        SINGLE_CLAIM,
        [create_assessment(supporting=["S1"])]
    ),
    (
        "Supported by multiple sources",
        SINGLE_CLAIM,
        [create_assessment(supporting=["S1", "S2"])]
    ),
    (
        "Partially supported claim",
        SINGLE_CLAIM,
        [
            create_assessment(
                status="partially_supported",
                supporting=["S1"]
            )
        ]
    ),
    (
        "Unsupported claim",
        SINGLE_CLAIM,
        [create_assessment(status="unsupported")]
    ),
    (
        "Contradicted claim",
        SINGLE_CLAIM,
        [
            create_assessment(
                status="contradicted",
                contradicting=["S1"]
            )
        ]
    ),
    (
        "Contradicted compound claim",
        SINGLE_CLAIM,
        [
            create_assessment(
                status="contradicted",
                supporting=["S1"],
                contradicting=["S2"]
            )
        ]
    ),
    (
        "Not applicable claim",
        SINGLE_CLAIM,
        [create_assessment(status="not_applicable")]
    ),
    (
        "Unverifiable claim",
        SINGLE_CLAIM,
        [create_assessment(status="unverifiable")]
    ),
    (
        "Unverifiable conflicting evidence",
        SINGLE_CLAIM,
        [
            create_assessment(
                status="unverifiable",
                supporting=["S1"],
                contradicting=["S2"]
            )
        ]
    ),
    (
        "Unverifiable conflict within same source",
        SINGLE_CLAIM,
        [
            create_assessment(
                status="unverifiable",
                supporting=["S1"],
                contradicting=["S1"]
            )
        ]
    ),
    (
        "Unsupported claim without evidence",
        [CLAIMS[2]],
        [
            create_assessment(
                claim_id="C3",
                status="unsupported"
            )
        ]
    ),
    (
        "Not applicable without evidence",
        [CLAIMS[2]],
        [
            create_assessment(
                claim_id="C3",
                status="not_applicable"
            )
        ]
    ),
    (
        "Multiple assessments",
        CLAIMS,
        [
            create_assessment(
                claim_id="C1",
                supporting=["S1"]
            ),
            create_assessment(
                claim_id="C2",
                supporting=["S3"]
            ),
            create_assessment(
                claim_id="C3",
                status="unsupported"
            )
        ]
    ),
    (
        "Assessments returned out of order",
        CLAIMS,
        [
            create_assessment(
                claim_id="C3",
                status="unsupported"
            ),
            create_assessment(
                claim_id="C1",
                supporting=["S1"]
            ),
            create_assessment(
                claim_id="C2",
                supporting=["S3"]
            )
        ]
    ),
    (
        "Preserve supporting source order",
        SINGLE_CLAIM,
        [
            create_assessment(
                supporting=["S2", "S1"]
            )
        ]
    ),
    (
        "Reasoning whitespace normalization",
        SINGLE_CLAIM,
        [
            create_assessment(
                supporting=["S1"],
                reasoning="  Evidence supports the claim.  "
            )
        ]
    ),
    (
        "Unicode reasoning",
        SINGLE_CLAIM,
        [
            create_assessment(
                supporting=["S1"],
                reasoning="The amount is ₹500 — not ₹600."
            )
        ]
    ),
    (
        "Multiline reasoning",
        SINGLE_CLAIM,
        [
            create_assessment(
                supporting=["S1"],
                reasoning="First assertion.\nSecond assertion."
            )
        ]
    )
]


for index, case in enumerate(VALID_CASES, start=1):

    name, claims, assessments = case

    print(f"\nValid test {index}: {name}")

    original_claims = deepcopy(claims)

    result = parse_grounding_response(
        response_text=serialize(*assessments),
        claims=claims
    )

    assert result["response_validation_passed"] is True

    assert result["assessment_count"] == len(claims)

    expected_lookup = {
        assessment["claim_id"]: assessment
        for assessment in assessments
    }

    expected_assessments = [
        {
            **expected_lookup[claim["claim_id"]],
            "reasoning": expected_lookup[
                claim["claim_id"]
            ]["reasoning"].strip()
        }
        for claim in claims
    ]

    assert result["assessments"] == expected_assessments

    expected_counts = {
        status: 0
        for status in GROUNDING_STATUSES
    }

    for assessment in assessments:

        expected_counts[
            assessment["grounding_status"]
        ] += 1

    assert result["status_counts"] == expected_counts

    assert sum(
        result["status_counts"].values()
    ) == len(claims)

    assert claims == original_claims

    assert json.loads(json.dumps(result)) == result

    print("Assessment count:", result["assessment_count"])

    print(
        "Claim IDs:",
        [
            assessment["claim_id"]
            for assessment in result["assessments"]
        ]
    )

    print("Status counts:", result["status_counts"])
    print("Result: PASSED")

    passed += 1


# ==========================================================
# SECTION 2: INVALID JSON AND RESPONSE STRUCTURE
# ==========================================================

print("\n" + "=" * 75)
print("INVALID JSON AND RESPONSE STRUCTURE TESTS")
print("=" * 75)


STRUCTURE_CASES = [
    ("Empty response", ""),
    ("Whitespace response", "   \n\t"),
    ("Invalid JSON", "{invalid json}"),
    ("Truncated JSON", '{"assessments": ['),
    (
        "Markdown code fences",
        f"```json\n{VALID_RESPONSE}\n```"
    ),
    (
        "Commentary before JSON",
        f"Here is the result:\n{VALID_RESPONSE}"
    ),
    (
        "Commentary after JSON",
        f"{VALID_RESPONSE}\nVerification complete."
    ),
    ("JSON array", "[]"),
    ("JSON null", "null"),
    ("JSON string", '"assessment"'),
    ("JSON integer", "123"),
    ("Empty JSON object", "{}"),
    ("Incorrect root field", '{"results": []}'),
    (
        "Unexpected root field",
        json.dumps({
            "assessments": [VALID_ASSESSMENT],
            "extra": True
        })
    ),
    (
        "Duplicate root keys",
        '{"assessments": [], "assessments": []}'
    ),
    (
        "Duplicate nested keys",
        '{"assessments": [{"claim_id": "C1", '
        '"claim_id": "C2"}]}'
    ),
    (
        "Nonstandard NaN constant",
        '{"assessments": NaN}'
    ),
    (
        "Nonstandard Infinity constant",
        '{"assessments": Infinity}'
    ),
    (
        "Nonstandard negative Infinity",
        '{"assessments": -Infinity}'
    ),
    (
        "Assessments as object",
        '{"assessments": {}}'
    ),
    (
        "Assessments as string",
        '{"assessments": "invalid"}'
    ),
    (
        "Assessments as null",
        '{"assessments": null}'
    ),
    (
        "Assessment as string",
        '{"assessments": ["invalid"]}'
    ),
    (
        "Assessment as integer",
        '{"assessments": [123]}'
    ),
    (
        "Assessment as null",
        '{"assessments": [null]}'
    )
]


def assert_rejected(response, claims, expected_error):

    try:

        parse_grounding_response(
            response_text=response,
            claims=claims
        )

    except expected_error as error:

        print("Expected error:", error)

    else:

        raise AssertionError(
            f"Expected {expected_error.__name__}"
        )


for index, case in enumerate(STRUCTURE_CASES, start=1):

    name, response = case

    print(f"\nStructure test {index}: {name}")

    assert_rejected(
        response,
        SINGLE_CLAIM,
        GroundingResponseError
    )

    print("Result: PASSED")

    passed += 1


# ==========================================================
# SECTION 3: ASSESSMENT FIELD VALIDATION
# ==========================================================

print("\n" + "=" * 75)
print("ASSESSMENT FIELD VALIDATION TESTS")
print("=" * 75)


FIELD_CASES = []


# Test every required field independently.

for field in VALID_ASSESSMENT:

    invalid = deepcopy(VALID_ASSESSMENT)

    del invalid[field]

    FIELD_CASES.append((
        f"Missing required field: {field}",
        invalid
    ))


FIELD_CASES.extend([
    (
        "Unexpected assessment field",
        {
            **VALID_ASSESSMENT,
            "confidence": 0.99
        }
    ),
    (
        "Unknown claim identifier",
        {
            **VALID_ASSESSMENT,
            "claim_id": "C99"
        }
    ),
    (
        "Integer claim identifier",
        {
            **VALID_ASSESSMENT,
            "claim_id": 1
        }
    ),
    (
        "Null claim identifier",
        {
            **VALID_ASSESSMENT,
            "claim_id": None
        }
    ),
    (
        "Empty claim identifier",
        {
            **VALID_ASSESSMENT,
            "claim_id": ""
        }
    ),
    (
        "Unknown grounding status",
        {
            **VALID_ASSESSMENT,
            "grounding_status": "verified"
        }
    ),
    (
        "Incorrect status capitalization",
        {
            **VALID_ASSESSMENT,
            "grounding_status": "SUPPORTED"
        }
    ),
    (
        "Null grounding status",
        {
            **VALID_ASSESSMENT,
            "grounding_status": None
        }
    ),
    (
        "List grounding status",
        {
            **VALID_ASSESSMENT,
            "grounding_status": ["supported"]
        }
    ),
    (
        "Empty reasoning",
        {
            **VALID_ASSESSMENT,
            "reasoning": ""
        }
    ),
    (
        "Whitespace reasoning",
        {
            **VALID_ASSESSMENT,
            "reasoning": "   "
        }
    ),
    (
        "Null reasoning",
        {
            **VALID_ASSESSMENT,
            "reasoning": None
        }
    ),
    (
        "Integer reasoning",
        {
            **VALID_ASSESSMENT,
            "reasoning": 123
        }
    ),
    (
        "Supporting IDs as string",
        {
            **VALID_ASSESSMENT,
            "supporting_source_ids": "S1"
        }
    ),
    (
        "Supporting IDs as null",
        {
            **VALID_ASSESSMENT,
            "supporting_source_ids": None
        }
    ),
    (
        "Contradicting IDs as object",
        {
            **VALID_ASSESSMENT,
            "contradicting_source_ids": {}
        }
    ),
    (
        "Non-string supporting source identifier",
        {
            **VALID_ASSESSMENT,
            "supporting_source_ids": [1]
        }
    ),
    (
        "Non-string contradicting source identifier",
        {
            **VALID_ASSESSMENT,
            "contradicting_source_ids": [None]
        }
    ),
    (
        "Duplicate supporting source identifiers",
        {
            **VALID_ASSESSMENT,
            "supporting_source_ids": ["S1", "S1"]
        }
    ),
    (
        "Duplicate contradicting source identifiers",
        create_assessment(
            status="contradicted",
            contradicting=["S1", "S1"]
        )
    ),
    (
        "Fabricated supporting source",
        create_assessment(
            supporting=["S99"]
        )
    ),
    (
        "Fabricated contradicting source",
        create_assessment(
            status="contradicted",
            contradicting=["S99"]
        )
    ),
    (
        "Source belonging to another claim",
        create_assessment(
            supporting=["S3"]
        )
    ),
    (
        "Mixed valid and fabricated sources",
        create_assessment(
            supporting=["S1", "S99"]
        )
    )
])


for index, case in enumerate(FIELD_CASES, start=1):

    name, assessment = case

    print(f"\nField test {index}: {name}")

    assert_rejected(
        serialize(assessment),
        SINGLE_CLAIM,
        GroundingResponseError
    )

    print("Result: PASSED")

    passed += 1


# ==========================================================
# SECTION 4: STATUS CONSISTENCY VALIDATION
# ==========================================================

print("\n" + "=" * 75)
print("GROUNDING STATUS CONSISTENCY TESTS")
print("=" * 75)


CONSISTENCY_CASES = [
    (
        "Supported without supporting IDs",
        create_assessment(status="supported")
    ),
    (
        "Supported with contradicting evidence",
        create_assessment(
            supporting=["S1"],
            contradicting=["S2"]
        )
    ),
    (
        "Partially supported without supporting IDs",
        create_assessment(
            status="partially_supported"
        )
    ),
    (
        "Partially supported with contradiction",
        create_assessment(
            status="partially_supported",
            supporting=["S1"],
            contradicting=["S2"]
        )
    ),
    (
        "Contradicted without contradicting IDs",
        create_assessment(
            status="contradicted"
        )
    ),
    (
        "Contradicted with only supporting IDs",
        create_assessment(
            status="contradicted",
            supporting=["S1"]
        )
    ),
    (
        "Unsupported with supporting IDs",
        create_assessment(
            status="unsupported",
            supporting=["S1"]
        )
    ),
    (
        "Unsupported with contradicting IDs",
        create_assessment(
            status="unsupported",
            contradicting=["S1"]
        )
    ),
    (
        "Not applicable with supporting IDs",
        create_assessment(
            status="not_applicable",
            supporting=["S1"]
        )
    ),
    (
        "Not applicable with contradicting IDs",
        create_assessment(
            status="not_applicable",
            contradicting=["S1"]
        )
    )
]


for index, case in enumerate(
    CONSISTENCY_CASES,
    start=1
):

    name, assessment = case

    print(f"\nConsistency test {index}: {name}")

    assert_rejected(
        serialize(assessment),
        SINGLE_CLAIM,
        GroundingResponseError
    )

    print("Result: PASSED")

    passed += 1


# ==========================================================
# SECTION 5: CLAIM COVERAGE AND EVIDENCE ISOLATION
# ==========================================================

print("\n" + "=" * 75)
print("CLAIM COVERAGE AND EVIDENCE ISOLATION TESTS")
print("=" * 75)


COVERAGE_CASES = [
    (
        "Empty assessments",
        serialize(),
        SINGLE_CLAIM
    ),
    (
        "Missing claim assessments",
        VALID_RESPONSE,
        CLAIMS
    ),
    (
        "Duplicate claim assessment",
        serialize(
            VALID_ASSESSMENT,
            VALID_ASSESSMENT
        ),
        SINGLE_CLAIM
    ),
    (
        "Additional unknown claim assessment",
        serialize(
            VALID_ASSESSMENT,
            create_assessment(
                claim_id="C99",
                status="unsupported"
            )
        ),
        SINGLE_CLAIM
    ),
    (
        "Supported claim without associated evidence",
        serialize(
            create_assessment(
                claim_id="C3",
                status="supported"
            )
        ),
        [CLAIMS[2]]
    ),
    (
        "Fabricated evidence for uncited claim",
        serialize(
            create_assessment(
                claim_id="C3",
                supporting=["S1"]
            )
        ),
        [CLAIMS[2]]
    ),
    (
        "Cross-claim evidence leakage",
        serialize(
            create_assessment(
                claim_id="C1",
                supporting=["S3"]
            ),
            create_assessment(
                claim_id="C2",
                supporting=["S1"]
            ),
            create_assessment(
                claim_id="C3",
                status="unsupported"
            )
        ),
        CLAIMS
    )
]


for index, case in enumerate(COVERAGE_CASES, start=1):

    name, response, claims = case

    print(f"\nCoverage test {index}: {name}")

    assert_rejected(
        response,
        claims,
        GroundingResponseError
    )

    print("Result: PASSED")

    passed += 1


# ==========================================================
# SECTION 6: INVALID FUNCTION INPUTS
# ==========================================================

print("\n" + "=" * 75)
print("INVALID FUNCTION INPUT TESTS")
print("=" * 75)


INPUT_CASES = [
    (
        "None response",
        None,
        SINGLE_CLAIM,
        TypeError
    ),
    (
        "Integer response",
        123,
        SINGLE_CLAIM,
        TypeError
    ),
    (
        "Dictionary response",
        {"assessments": []},
        SINGLE_CLAIM,
        TypeError
    ),
    (
        "None claims",
        VALID_RESPONSE,
        None,
        TypeError
    ),
    (
        "Dictionary claims",
        VALID_RESPONSE,
        {},
        TypeError
    ),
    (
        "Empty claims",
        VALID_RESPONSE,
        [],
        ValueError
    ),
    (
        "Duplicate input claim identifiers",
        VALID_RESPONSE,
        [CLAIMS[0], CLAIMS[0]],
        ValueError
    ),
    (
        "Empty input claim identifier",
        VALID_RESPONSE,
        [create_claim("", ["S1"])],
        ValueError
    ),
    (
        "Integer input claim identifier",
        VALID_RESPONSE,
        [create_claim(1, ["S1"])],
        TypeError
    ),
    (
        "Missing input claim identifier",
        VALID_RESPONSE,
        [{"evidence": []}],
        KeyError
    ),
    (
        "Missing input evidence",
        VALID_RESPONSE,
        [{"claim_id": "C1"}],
        KeyError
    ),
    (
        "Missing input evidence source identifier",
        VALID_RESPONSE,
        [
            {
                "claim_id": "C1",
                "evidence": [{"content": "Evidence"}]
            }
        ],
        KeyError
    )
]


for index, case in enumerate(INPUT_CASES, start=1):

    name, response, claims, expected_error = case

    print(f"\nInput test {index}: {name}")

    assert_rejected(
        response,
        claims,
        expected_error
    )

    print("Result: PASSED")

    passed += 1


# ==========================================================
# SECTION 7: SAMPLE VALIDATED RESPONSE
# ==========================================================

print("\n" + "=" * 75)
print("SAMPLE VALIDATED GROUNDING RESPONSE")
print("=" * 75)


sample_response = serialize(
    create_assessment(
        claim_id="C3",
        status="unsupported",
        reasoning="No associated evidence is available."
    ),
    create_assessment(
        claim_id="C1",
        supporting=["S1"],
        reasoning="The cited evidence supports the claim."
    ),
    create_assessment(
        claim_id="C2",
        status="contradicted",
        contradicting=["S3"],
        reasoning="The cited evidence conflicts with the claim."
    )
)


sample_result = parse_grounding_response(
    response_text=sample_response,
    claims=CLAIMS
)


print(json.dumps(sample_result, indent=4))


total_tests = (
    len(VALID_CASES)
    + len(STRUCTURE_CASES)
    + len(FIELD_CASES)
    + len(CONSISTENCY_CASES)
    + len(COVERAGE_CASES)
    + len(INPUT_CASES)
)


print("\n" + "=" * 75)
print(f"Tests passed: {passed}/{total_tests}")
print("All grounding response parser tests passed.")
print("=" * 75)
