
import json

from copy import deepcopy
from unittest.mock import patch

from app.generation.grounding_verifier import (
    DEFAULT_BATCH_SIZE,
    MAX_BATCH_SIZE,
    MAX_CLAIMS,
    MAX_PROMPT_CHARACTERS,
    GroundingVerificationError,
    prepare_grounding_batches,
    calculate_grounding_metrics,
    verify_claim_grounding
)

from app.generation.grounding_response_parser import (
    GROUNDING_STATUSES,
    GroundingResponseError
)


MOCK_TARGET = (
    "app.generation.grounding_verifier."
    "generate_llm_response"
)


def create_claim(index, with_evidence=True):

    return {
        "claim_id": f"C{index}",
        "claim_text": f"Example claim {index}.",
        "is_heading": False,
        "evidence": [
            {
                "source_id": f"S{index}",
                "content": f"Evidence for claim {index}."
            }
        ] if with_evidence else []
    }


def create_claims(count):

    return [
        create_claim(index)
        for index in range(1, count + 1)
    ]


def create_assessment(
    index,
    status="supported"
):

    supporting = []

    contradicting = []

    if status in {
        "supported",
        "partially_supported"
    }:

        supporting = [f"S{index}"]

    elif status == "contradicted":

        contradicting = [f"S{index}"]

    return {
        "claim_id": f"C{index}",
        "grounding_status": status,
        "reasoning": f"Assessment for claim {index}.",
        "supporting_source_ids": supporting,
        "contradicting_source_ids": contradicting
    }


def create_llm_response(
    assessments,
    finish_reason="stop",
    usage=None
):

    return {
        "answer": json.dumps({
            "assessments": assessments
        }),
        "provider": "groq",
        "model": "openai/gpt-oss-120b",
        "finish_reason": finish_reason,
        "usage": usage if usage is not None else {
            "prompt_tokens": 500,
            "completion_tokens": 200,
            "total_tokens": 700
        }
    }


def assert_raises(expected_error, function):

    try:

        function()

    except expected_error as error:

        print("Expected error:", error)

    else:

        raise AssertionError(
            f"Expected {expected_error.__name__}"
        )


passed = 0


def run_test(name, function):

    global passed

    print(f"\nTest {passed + 1}: {name}")

    function()

    passed += 1

    print("Result: PASSED")


# ==========================================================
# SECTION 1: BATCH PREPARATION
# ==========================================================

print("=" * 75)
print("BATCH PREPARATION TESTS")
print("=" * 75)


BATCH_CASES = [
    (0, 4, []),
    (1, 4, [1]),
    (3, 4, [3]),
    (4, 4, [4]),
    (5, 4, [4, 1]),
    (8, 4, [4, 4]),
    (10, 4, [4, 4, 2]),
    (20, 4, [4, 4, 4, 4, 4]),
    (5, 1, [1, 1, 1, 1, 1]),
    (5, 2, [2, 2, 1]),
    (7, 3, [3, 3, 1])
]


def test_batch_preparation(
    count,
    batch_size,
    expected_sizes
):

    claims = create_claims(count)

    original = deepcopy(claims)

    with patch(MOCK_TARGET) as mock_llm:

        batches = prepare_grounding_batches(
            claims=claims,
            batch_size=batch_size
        )

        mock_llm.assert_not_called()

    actual_sizes = [
        len(batch["claims"])
        for batch in batches
    ]

    assert actual_sizes == expected_sizes

    flattened_ids = [
        claim["claim_id"]
        for batch in batches
        for claim in batch["claims"]
    ]

    assert flattened_ids == [
        claim["claim_id"]
        for claim in claims
    ]

    for index, batch in enumerate(batches, start=1):

        assert batch["batch_number"] == index

        assert (
            batch["prompt"]["claim_count"]
            == len(batch["claims"])
        )

        assert (
            batch["prompt"]["claim_ids"]
            == [
                claim["claim_id"]
                for claim in batch["claims"]
            ]
        )

        assert batch["prompt_characters"] == (
            len(batch["prompt"]["system_prompt"])
            + len(batch["prompt"]["user_prompt"])
        )

        assert (
            batch["prompt_characters"]
            <= MAX_PROMPT_CHARACTERS
        )

    assert claims == original

    print("Claims:", count)
    print("Batch size:", batch_size)
    print("Batch distribution:", actual_sizes)


for count, size, expected in BATCH_CASES:

    run_test(
        f"{count} claims with batch size {size}",
        lambda: test_batch_preparation(
            count,
            size,
            expected
        )
    )


# ==========================================================
# SECTION 2: INVALID BATCH INPUTS
# ==========================================================

print("\n" + "=" * 75)
print("INVALID BATCH INPUT TESTS")
print("=" * 75)


oversized_claim = create_claim(1)

oversized_claim["evidence"][0]["content"] = (
    "A" * MAX_PROMPT_CHARACTERS
)


INVALID_BATCH_CASES = [
    ("None claims", None, 4, TypeError),
    ("Dictionary claims", {}, 4, TypeError),
    ("String claims", "invalid", 4, TypeError),
    ("Zero batch size", create_claims(1), 0, ValueError),
    ("Negative batch size", create_claims(1), -1, ValueError),
    (
        "Excessive batch size",
        create_claims(1),
        MAX_BATCH_SIZE + 1,
        ValueError
    ),
    ("Float batch size", create_claims(1), 2.5, TypeError),
    ("Boolean batch size", create_claims(1), True, TypeError),
    ("String batch size", create_claims(1), "4", TypeError),
    (
        "Excessive claim count",
        create_claims(MAX_CLAIMS + 1),
        4,
        ValueError
    ),
    (
        "Duplicate claim identifiers",
        [create_claim(1), create_claim(1)],
        4,
        ValueError
    ),
    (
        "Duplicate identifiers across batches",
        create_claims(4) + [create_claim(1)],
        4,
        ValueError
    ),
    (
        "Empty claim identifier",
        [{**create_claim(1), "claim_id": ""}],
        4,
        ValueError
    ),
    (
        "Integer claim identifier",
        [{**create_claim(1), "claim_id": 1}],
        4,
        TypeError
    ),
    (
        "Missing claim identifier",
        [{"evidence": []}],
        4,
        KeyError
    ),
    (
        "Oversized prompt",
        [oversized_claim],
        4,
        GroundingVerificationError
    ),
    (
        "Oversized prompt in later batch",
        create_claims(4) + [
            {
                **oversized_claim,
                "claim_id": "C5"
            }
        ],
        4,
        GroundingVerificationError
    )
]


def test_invalid_batch(claims, size, error):

    with patch(MOCK_TARGET) as mock_llm:

        assert_raises(
            error,
            lambda: verify_claim_grounding(
                claims=claims,
                batch_size=size
            )
        )

        mock_llm.assert_not_called()

    print("API requests: 0")


for name, claims, size, error in INVALID_BATCH_CASES:

    run_test(
        name,
        lambda: test_invalid_batch(
            claims,
            size,
            error
        )
    )


# ==========================================================
# SECTION 3: GROUNDING METRICS
# ==========================================================

print("\n" + "=" * 75)
print("GROUNDING METRIC TESTS")
print("=" * 75)


METRIC_CASES = [
    ("No claims", {}, 0, None, False),
    ("All supported", {"supported": 5}, 5, 1.0, True),
    ("All unsupported", {"unsupported": 5}, 5, 0.0, False),
    ("All contradicted", {"contradicted": 3}, 3, 0.0, False),
    ("All partial", {"partially_supported": 3}, 3, 0.0, False),
    ("All unverifiable", {"unverifiable": 3}, 3, 0.0, False),
    ("All not applicable", {"not_applicable": 3}, 0, None, False),
    (
        "Supported and not applicable",
        {"supported": 3, "not_applicable": 2},
        3,
        1.0,
        True
    ),
    (
        "Mixed grounding statuses",
        {
            "supported": 2,
            "partially_supported": 1,
            "unsupported": 1,
            "contradicted": 1,
            "unverifiable": 1,
            "not_applicable": 2
        },
        6,
        0.3333,
        False
    ),
    (
        "Unverifiable included in denominator",
        {"supported": 1, "unverifiable": 1},
        2,
        0.5,
        False
    ),
    (
        "Partial support receives no full credit",
        {"supported": 1, "partially_supported": 1},
        2,
        0.5,
        False
    ),
    (
        "Coverage rounding",
        {"supported": 2, "unsupported": 1},
        3,
        0.6667,
        False
    )
]


def test_metrics(
    supplied_counts,
    applicable,
    coverage,
    all_supported
):

    counts = {
        status: supplied_counts.get(status, 0)
        for status in GROUNDING_STATUSES
    }

    result = calculate_grounding_metrics(counts)

    assert result["assessment_count"] == sum(counts.values())

    assert result["applicable_claim_count"] == applicable

    assert result["supported_claim_count"] == counts["supported"]

    assert (
        result["not_applicable_claim_count"]
        == counts["not_applicable"]
    )

    assert result["grounding_coverage"] == coverage

    assert (
        result["all_applicable_claims_supported"]
        is all_supported
    )

    print("Applicable claims:", applicable)
    print("Grounding coverage:", coverage)
    print("All supported:", all_supported)


for name, counts, applicable, coverage, supported in METRIC_CASES:

    run_test(
        name,
        lambda: test_metrics(
            counts,
            applicable,
            coverage,
            supported
        )
    )


# ==========================================================
# SECTION 4: SUCCESSFUL MOCKED VERIFICATION
# ==========================================================

print("\n" + "=" * 75)
print("SUCCESSFUL MOCKED VERIFICATION TESTS")
print("=" * 75)


def test_empty_claims():

    with patch(MOCK_TARGET) as mock_llm:

        result = verify_claim_grounding([])

        mock_llm.assert_not_called()

    assert result["verification_status"] == "skipped"
    assert result["semantic_verification_performed"] is False
    assert result["response_validation_passed"] is None
    assert result["claim_count"] == 0
    assert result["assessment_count"] == 0
    assert result["assessments"] == []
    assert result["batches"] == []
    assert result["batch_count"] == 0
    assert result["llm_request_count"] == 0
    assert result["grounding_coverage"] is None
    assert result["all_applicable_claims_supported"] is False

    assert result["usage"] == {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0
    }


def test_successful_verification(
    statuses,
    batch_size=DEFAULT_BATCH_SIZE,
    reverse_order=False
):

    claims = create_claims(len(statuses))

    original_claims = deepcopy(claims)

    assessments = [
        create_assessment(index, status)
        for index, status in enumerate(statuses, start=1)
    ]

    responses = []

    for start in range(0, len(assessments), batch_size):

        batch = assessments[start:start + batch_size]

        if reverse_order:

            batch = list(reversed(batch))

        responses.append(create_llm_response(batch))

    with patch(
        MOCK_TARGET,
        side_effect=responses
    ) as mock_llm:

        result = verify_claim_grounding(
            claims=claims,
            batch_size=batch_size
        )

        assert mock_llm.call_count == len(responses)

        # Verify exact prompt forwarding.

        prepared = prepare_grounding_batches(
            claims,
            batch_size
        )

        for call, batch in zip(
            mock_llm.call_args_list,
            prepared
        ):

            assert call.kwargs == {
                "system_prompt": (
                    batch["prompt"]["system_prompt"]
                ),
                "user_prompt": (
                    batch["prompt"]["user_prompt"]
                )
            }

    expected_counts = {
        status: statuses.count(status)
        for status in GROUNDING_STATUSES
    }

    assert result["verification_status"] == "completed"

    assert result["semantic_verification_performed"] is True

    assert result["response_validation_passed"] is True

    assert result["assessments"] == assessments

    assert result["claim_count"] == len(claims)

    assert result["assessment_count"] == len(claims)

    assert result["status_counts"] == expected_counts

    assert result["batch_count"] == len(responses)

    assert result["llm_request_count"] == len(responses)

    assert result["batch_size"] == batch_size

    assert result["usage_complete"] is True

    assert result["usage"] == {
        "prompt_tokens": 500 * len(responses),
        "completion_tokens": 200 * len(responses),
        "total_tokens": 700 * len(responses)
    }

    applicable = (
        len(statuses)
        - statuses.count("not_applicable")
    )

    expected_coverage = (
        round(statuses.count("supported") / applicable, 4)
        if applicable else None
    )

    assert result["grounding_coverage"] == expected_coverage

    assert result["all_applicable_claims_supported"] == (
        applicable > 0
        and statuses.count("supported") == applicable
    )

    for index, batch in enumerate(result["batches"], start=1):

        assert batch["batch_number"] == index
        assert batch["provider"] == "groq"
        assert batch["model"] == "openai/gpt-oss-120b"
        assert batch["finish_reason"] == "stop"
        assert batch["response_validation_passed"] is True
        assert batch["latency_seconds"] >= 0

    assert result["latency_seconds"] >= 0

    assert claims == original_claims

    assert json.loads(json.dumps(result)) == result

    print("Claims:", result["claim_count"])
    print("Batches:", result["batch_count"])
    print("Mocked requests:", result["llm_request_count"])
    print("Status counts:", result["status_counts"])
    print("Grounding coverage:", result["grounding_coverage"])
    print("Usage:", result["usage"])

    return result


run_test("Empty claim list", test_empty_claims)


SUCCESS_CASES = [
    ("Single supported claim", ["supported"], 4, False),
    ("Four supported claims", ["supported"] * 4, 4, False),
    ("Five supported claims", ["supported"] * 5, 4, False),
    ("Ten supported claims", ["supported"] * 10, 4, False),
    ("Maximum claim count", ["supported"] * 20, 4, False),
    (
        "All six grounding statuses",
        [
            "supported",
            "partially_supported",
            "unsupported",
            "contradicted",
            "not_applicable",
            "unverifiable"
        ],
        4,
        False
    ),
    (
        "All not applicable",
        ["not_applicable"] * 3,
        4,
        False
    ),
    (
        "All unsupported",
        ["unsupported"] * 3,
        4,
        False
    ),
    (
        "Supported with non-factual candidates",
        ["supported", "not_applicable", "supported"],
        4,
        False
    ),
    (
        "Out-of-order assessments",
        ["supported"] * 7,
        4,
        True
    ),
    (
        "Custom batch size one",
        ["supported"] * 3,
        1,
        False
    ),
    (
        "Custom batch size two",
        ["supported"] * 5,
        2,
        False
    )
]


for name, statuses, size, reverse in SUCCESS_CASES:

    run_test(
        name,
        lambda: test_successful_verification(
            statuses,
            size,
            reverse
        )
    )


# ==========================================================
# SECTION 5: TOKEN USAGE HANDLING
# ==========================================================

print("\n" + "=" * 75)
print("TOKEN USAGE HANDLING TESTS")
print("=" * 75)


USAGE_CASES = [
    ("Missing usage field", "missing"),
    ("Null usage", None),
    ("Empty usage dictionary", {}),
    ("Invalid usage type", "invalid"),
    (
        "Missing token count",
        {
            "prompt_tokens": 500,
            "completion_tokens": 200
        }
    ),
    (
        "Null token count",
        {
            "prompt_tokens": None,
            "completion_tokens": 200,
            "total_tokens": 700
        }
    ),
    (
        "Negative token count",
        {
            "prompt_tokens": -1,
            "completion_tokens": 200,
            "total_tokens": 700
        }
    ),
    (
        "Float token count",
        {
            "prompt_tokens": 500.5,
            "completion_tokens": 200,
            "total_tokens": 700
        }
    ),
    (
        "Boolean token count",
        {
            "prompt_tokens": True,
            "completion_tokens": 200,
            "total_tokens": 700
        }
    )
]


def test_incomplete_usage(usage):

    response = create_llm_response([
        create_assessment(1)
    ])

    if usage == "missing":

        del response["usage"]

    else:

        response["usage"] = usage

    with patch(
        MOCK_TARGET,
        return_value=response
    ) as mock_llm:

        result = verify_claim_grounding(
            create_claims(1)
        )

        mock_llm.assert_called_once()

    assert result["verification_status"] == "completed"

    assert result["usage_complete"] is False

    assert result["usage"] == {
        "prompt_tokens": None,
        "completion_tokens": None,
        "total_tokens": None
    }

    assert result["grounding_coverage"] == 1.0

    print("Usage complete:", result["usage_complete"])
    print("Aggregated usage:", result["usage"])


for name, usage in USAGE_CASES:

    run_test(
        name,
        lambda: test_incomplete_usage(usage)
    )


def test_incomplete_usage_later_batch():

    first_response = create_llm_response([
        create_assessment(index)
        for index in range(1, 5)
    ])

    second_response = create_llm_response([
        create_assessment(5)
    ])

    second_response["usage"] = None

    with patch(
        MOCK_TARGET,
        side_effect=[first_response, second_response]
    ) as mock_llm:

        result = verify_claim_grounding(
            create_claims(5)
        )

        assert mock_llm.call_count == 2

    assert result["usage_complete"] is False

    assert all(
        value is None
        for value in result["usage"].values()
    )

    assert result["assessment_count"] == 5


run_test(
    "Incomplete usage in later batch",
    test_incomplete_usage_later_batch
)


# ==========================================================
# SECTION 6: VERIFICATION FAILURE HANDLING
# ==========================================================

print("\n" + "=" * 75)
print("VERIFICATION FAILURE HANDLING TESTS")
print("=" * 75)


FAILURE_CASES = [
    (
        "Truncated model response",
        create_llm_response(
            [create_assessment(1)],
            finish_reason="length"
        ),
        GroundingVerificationError
    ),
    (
        "Content-filtered response",
        create_llm_response(
            [create_assessment(1)],
            finish_reason="content_filter"
        ),
        GroundingVerificationError
    ),
    (
        "Missing completion status",
        create_llm_response(
            [create_assessment(1)],
            finish_reason=None
        ),
        GroundingVerificationError
    ),
    (
        "Invalid JSON response",
        {
            **create_llm_response([]),
            "answer": "{invalid json}"
        },
        GroundingResponseError
    ),
    (
        "Empty model response",
        {
            **create_llm_response([]),
            "answer": ""
        },
        GroundingResponseError
    ),
    (
        "Missing assessment",
        create_llm_response([]),
        GroundingResponseError
    ),
    (
        "Unknown claim assessment",
        create_llm_response([
            create_assessment(99)
        ]),
        GroundingResponseError
    ),
    (
        "Duplicate assessment",
        create_llm_response([
            create_assessment(1),
            create_assessment(1)
        ]),
        GroundingResponseError
    ),
    (
        "Fabricated supporting source",
        create_llm_response([
            {
                **create_assessment(1),
                "supporting_source_ids": ["S99"]
            }
        ]),
        GroundingResponseError
    ),
    (
        "Unsupported status with supporting evidence",
        create_llm_response([
            {
                **create_assessment(1),
                "grounding_status": "unsupported"
            }
        ]),
        GroundingResponseError
    )
]


def test_failed_response(response, error):

    with patch(
        MOCK_TARGET,
        return_value=response
    ) as mock_llm:

        assert_raises(
            error,
            lambda: verify_claim_grounding(
                create_claims(1)
            )
        )

        mock_llm.assert_called_once()

    print("Automatic retries: 0")


for name, response, error in FAILURE_CASES:

    run_test(
        name,
        lambda: test_failed_response(response, error)
    )


def test_provider_failure():

    with patch(
        MOCK_TARGET,
        side_effect=RuntimeError("Simulated provider failure")
    ) as mock_llm:

        assert_raises(
            RuntimeError,
            lambda: verify_claim_grounding(
                create_claims(1)
            )
        )

        mock_llm.assert_called_once()


def test_timeout_failure():

    with patch(
        MOCK_TARGET,
        side_effect=TimeoutError("Simulated timeout")
    ) as mock_llm:

        assert_raises(
            TimeoutError,
            lambda: verify_claim_grounding(
                create_claims(1)
            )
        )

        mock_llm.assert_called_once()


def test_later_batch_failure():

    first_response = create_llm_response([
        create_assessment(index)
        for index in range(1, 5)
    ])

    second_response = create_llm_response(
        [
            create_assessment(index)
            for index in range(5, 9)
        ],
        finish_reason="length"
    )

    with patch(
        MOCK_TARGET,
        side_effect=[first_response, second_response]
    ) as mock_llm:

        assert_raises(
            GroundingVerificationError,
            lambda: verify_claim_grounding(
                create_claims(10)
            )
        )

        # Third batch must never execute.

        assert mock_llm.call_count == 2

    print("Failed batch: 2")
    print("Remaining batch skipped: True")


def test_uncited_supported_claim():

    claims = [create_claim(1, with_evidence=False)]

    response = create_llm_response([
        create_assessment(1)
    ])

    with patch(
        MOCK_TARGET,
        return_value=response
    ) as mock_llm:

        assert_raises(
            GroundingResponseError,
            lambda: verify_claim_grounding(claims)
        )

        mock_llm.assert_called_once()


def test_cross_batch_claim_leakage():

    claims = create_claims(5)

    response = create_llm_response([
        create_assessment(1),
        create_assessment(2),
        create_assessment(3),
        create_assessment(5)
    ])

    with patch(
        MOCK_TARGET,
        return_value=response
    ) as mock_llm:

        assert_raises(
            GroundingResponseError,
            lambda: verify_claim_grounding(claims)
        )

        mock_llm.assert_called_once()


run_test("Provider failure", test_provider_failure)

run_test("Provider timeout", test_timeout_failure)

run_test("Later batch failure", test_later_batch_failure)

run_test("Uncited claim marked supported", test_uncited_supported_claim)

run_test("Cross-batch claim leakage", test_cross_batch_claim_leakage)


# ==========================================================
# SECTION 7: SAMPLE REPORT
# ==========================================================

print("\n" + "=" * 75)
print("SAMPLE SEMANTIC GROUNDING REPORT")
print("=" * 75)


sample_result = test_successful_verification([
    "supported",
    "supported",
    "unsupported",
    "contradicted",
    "not_applicable",
    "unverifiable"
])


print(json.dumps(sample_result, indent=4))


total_tests = (
    len(BATCH_CASES)
    + len(INVALID_BATCH_CASES)
    + len(METRIC_CASES)
    + len(SUCCESS_CASES)
    + 1
    + len(USAGE_CASES)
    + 1
    + len(FAILURE_CASES)
    + 5
)


assert passed == total_tests


print("\n" + "=" * 75)
print(f"Tests passed: {passed}/{total_tests}")
print("All semantic grounding verifier tests passed.")
print("Actual external API requests: 0")
print("=" * 75)
