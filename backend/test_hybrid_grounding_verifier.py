
import json
import unittest

from copy import deepcopy
from unittest.mock import patch

from app.generation.deterministic_grounding import (
    CANONICAL_ABSTENTION
)

from app.generation.grounding_verifier import (
    MAX_CLAIMS,
    MAX_BATCH_SIZE,
    MAX_PROMPT_CHARACTERS,
    GroundingVerificationError
)

from app.generation.grounding_response_parser import (
    GroundingResponseError,
    GROUNDING_STATUSES
)

from app.generation.hybrid_grounding_verifier import (
    merge_grounding_assessments,
    verify_hybrid_grounding
)

from app.generation.claim_evidence_mapper import (
    map_claims_to_evidence
)


LLM_TARGET = (
    "app.generation.grounding_verifier."
    "generate_llm_response"
)

SEMANTIC_TARGET = (
    "app.generation.hybrid_grounding_verifier."
    "verify_claim_grounding"
)


# ==========================================================
# TEST FIXTURES
# ==========================================================


def create_claim(
    index,
    deterministic=False,
    **overrides
):

    text = (
        CANONICAL_ABSTENTION
        if deterministic
        else f"Example factual claim {index}."
    )

    claim = {
        "claim_id": f"C{index}",
        "claim_text": text,
        "original_text": text,
        "is_heading": False,
        "evidence": [] if deterministic else [
            {
                "source_id": f"S{index}",
                "content": f"Evidence for claim {index}."
            }
        ],
        "cited_ids": (
            [] if deterministic else [f"S{index}"]
        ),
        "has_citations": not deterministic
    }

    claim.update(overrides)

    return claim


def create_assessment(
    index,
    status="supported"
):

    return {
        "claim_id": f"C{index}",
        "grounding_status": status,
        "reasoning": f"Assessment for claim {index}.",
        "supporting_source_ids": (
            [f"S{index}"]
            if status in {
                "supported",
                "partially_supported"
            }
            else []
        ),
        "contradicting_source_ids": (
            [f"S{index}"]
            if status == "contradicted"
            else []
        )
    }


def create_response(
    assessments,
    finish_reason="stop"
):

    return {
        "answer": json.dumps({
            "assessments": assessments
        }),
        "provider": "groq",
        "model": "openai/gpt-oss-120b",
        "finish_reason": finish_reason,
        "usage": {
            "prompt_tokens": 500,
            "completion_tokens": 200,
            "total_tokens": 700
        }
    }


def create_mock_responses(
    semantic_indices,
    batch_size=4,
    statuses=None,
    reverse_order=False
):

    statuses = statuses or {}

    responses = []

    for start in range(
        0,
        len(semantic_indices),
        batch_size
    ):

        indices = semantic_indices[
            start:start + batch_size
        ]

        assessments = [
            create_assessment(
                index,
                statuses.get(index, "supported")
            )
            for index in indices
        ]

        if reverse_order:

            assessments.reverse()

        responses.append(
            create_response(assessments)
        )

    return responses


# ==========================================================
# SECTION 1: ASSESSMENT MERGING
# ==========================================================


class TestAssessmentMerging(unittest.TestCase):

    def test_empty_merge(self):

        result = merge_grounding_assessments(
            [], [], []
        )

        self.assertEqual(result["assessments"], [])
        self.assertEqual(result["assessment_count"], 0)

        self.assertIsNone(
            result["response_validation_passed"]
        )

        self.assertEqual(
            set(result["status_counts"]),
            GROUNDING_STATUSES
        )

        self.assertEqual(
            sum(result["status_counts"].values()),
            0
        )


    def test_deterministic_only_merge(self):

        result = merge_grounding_assessments(
            [create_claim(1, True)],
            [create_assessment(1, "not_applicable")],
            []
        )

        self.assertEqual(result["assessment_count"], 1)

        self.assertTrue(
            result["response_validation_passed"]
        )


    def test_semantic_only_merge(self):

        result = merge_grounding_assessments(
            [create_claim(1)],
            [],
            [create_assessment(1)]
        )

        self.assertEqual(
            result["status_counts"]["supported"],
            1
        )


    def test_restore_original_order(self):

        claims = [
            create_claim(1),
            create_claim(2, True),
            create_claim(3)
        ]

        result = merge_grounding_assessments(
            claims,
            [create_assessment(2, "not_applicable")],
            [
                create_assessment(3),
                create_assessment(1)
            ]
        )

        self.assertEqual(
            [
                item["claim_id"]
                for item in result["assessments"]
            ],
            ["C1", "C2", "C3"]
        )


    def test_nonsequential_identifiers(self):

        result = merge_grounding_assessments(
            [
                create_claim(9),
                create_claim(2, True),
                create_claim(7)
            ],
            [create_assessment(2, "not_applicable")],
            [
                create_assessment(7),
                create_assessment(9)
            ]
        )

        self.assertEqual(
            [
                item["claim_id"]
                for item in result["assessments"]
            ],
            ["C9", "C2", "C7"]
        )


    def test_assessments_without_claims(self):

        with self.assertRaises(
            GroundingVerificationError
        ):

            merge_grounding_assessments(
                [],
                [],
                [create_assessment(1)]
            )


    def test_missing_assessment(self):

        with self.assertRaises(GroundingResponseError):

            merge_grounding_assessments(
                [create_claim(1)],
                [],
                []
            )


    def test_duplicate_assessment(self):

        with self.assertRaises(GroundingResponseError):

            merge_grounding_assessments(
                [create_claim(1)],
                [create_assessment(1)],
                [create_assessment(1)]
            )


    def test_unknown_claim_identifier(self):

        with self.assertRaises(GroundingResponseError):

            merge_grounding_assessments(
                [create_claim(1)],
                [],
                [create_assessment(99)]
            )


    def test_fabricated_source(self):

        assessment = create_assessment(1)

        assessment["supporting_source_ids"] = ["S99"]

        with self.assertRaises(GroundingResponseError):

            merge_grounding_assessments(
                [create_claim(1)],
                [],
                [assessment]
            )


    def test_cross_claim_source(self):

        assessment = create_assessment(1)

        assessment["supporting_source_ids"] = ["S2"]

        with self.assertRaises(GroundingResponseError):

            merge_grounding_assessments(
                [create_claim(1), create_claim(2)],
                [],
                [assessment, create_assessment(2)]
            )


    def test_invalid_grounding_status(self):

        with self.assertRaises(GroundingResponseError):

            merge_grounding_assessments(
                [create_claim(1)],
                [],
                [create_assessment(1, "unknown")]
            )


    def test_inconsistent_status(self):

        assessment = create_assessment(1)

        assessment["grounding_status"] = "unsupported"

        with self.assertRaises(GroundingResponseError):

            merge_grounding_assessments(
                [create_claim(1)],
                [],
                [assessment]
            )


    def test_merge_does_not_mutate_inputs(self):

        claims = [create_claim(1)]

        assessments = [create_assessment(1)]

        original_claims = deepcopy(claims)

        original_assessments = deepcopy(assessments)

        merge_grounding_assessments(
            claims,
            [],
            assessments
        )

        self.assertEqual(claims, original_claims)

        self.assertEqual(
            assessments,
            original_assessments
        )


# ==========================================================
# SECTION 2: HYBRID VERIFICATION MODES
# ==========================================================


class TestHybridVerificationModes(unittest.TestCase):

    def verify_scenario(
        self,
        claims,
        semantic_indices,
        expected_method,
        batch_size=4,
        statuses=None,
        reverse_order=False
    ):

        original = deepcopy(claims)

        responses = create_mock_responses(
            semantic_indices,
            batch_size,
            statuses,
            reverse_order
        )

        with patch(
            LLM_TARGET,
            side_effect=responses
        ) as mock_llm:

            result = verify_hybrid_grounding(
                claims,
                batch_size=batch_size
            )

            self.assertEqual(
                mock_llm.call_count,
                len(responses)
            )

        self.assertEqual(
            result["verification_method"],
            expected_method
        )

        self.assertEqual(
            result["claim_count"],
            len(claims)
        )

        self.assertEqual(
            result["assessment_count"],
            len(claims)
        )

        self.assertEqual(
            result["semantic_claim_count"],
            len(semantic_indices)
        )

        self.assertEqual(
            result["deterministic_claim_count"],
            len(claims) - len(semantic_indices)
        )

        self.assertEqual(
            result["llm_request_count"],
            len(responses)
        )

        self.assertEqual(
            result["batch_count"],
            len(responses)
        )

        self.assertEqual(
            result["batch_size"],
            batch_size
        )

        self.assertEqual(
            result["verification_status"],
            "completed" if claims else "skipped"
        )

        self.assertIs(
            result["response_validation_passed"],
            True if claims else None
        )

        self.assertIs(
            result["semantic_response_validation_passed"],
            True if semantic_indices else None
        )

        self.assertEqual(
            result["semantic_verification_performed"],
            bool(semantic_indices)
        )

        self.assertEqual(
            result["deterministic_verification_performed"],
            len(claims) > len(semantic_indices)
        )

        self.assertEqual(
            [
                assessment["claim_id"]
                for assessment in result["assessments"]
            ],
            [
                claim["claim_id"]
                for claim in claims
            ]
        )

        semantic_ids = {
            f"C{index}"
            for index in semantic_indices
        }

        expected_methods = {
            claim["claim_id"]: (
                "semantic"
                if claim["claim_id"] in semantic_ids
                else "deterministic"
            )
            for claim in claims
        }

        self.assertEqual(
            result["assessment_methods"],
            expected_methods
        )

        self.assertEqual(
            result["usage"],
            {
                "prompt_tokens": 500 * len(responses),
                "completion_tokens": 200 * len(responses),
                "total_tokens": 700 * len(responses)
            }
        )

        self.assertTrue(result["usage_complete"])

        self.assertGreaterEqual(
            result["latency_seconds"],
            0
        )

        self.assertGreaterEqual(
            result["semantic_latency_seconds"],
            0
        )

        self.assertEqual(claims, original)

        self.assertEqual(
            json.loads(json.dumps(result)),
            result
        )

        return result


    def test_empty_claims(self):

        result = self.verify_scenario(
            [], [], "none"
        )

        self.assertIsNone(
            result["grounding_coverage"]
        )

        self.assertFalse(
            result["all_applicable_claims_supported"]
        )


    def test_single_deterministic_claim(self):

        result = self.verify_scenario(
            [create_claim(1, True)],
            [],
            "deterministic"
        )

        self.assertEqual(
            result["status_counts"]["not_applicable"],
            1
        )

        self.assertIsNone(
            result["grounding_coverage"]
        )


    def test_multiple_deterministic_claims(self):

        self.verify_scenario(
            [
                create_claim(1, True),
                create_claim(2, True),
                create_claim(3, True)
            ],
            [],
            "deterministic"
        )


    def test_single_semantic_claim(self):

        self.verify_scenario(
            [create_claim(1)],
            [1],
            "semantic"
        )


    def test_multiple_semantic_batches(self):

        self.verify_scenario(
            [
                create_claim(index)
                for index in range(1, 10)
            ],
            list(range(1, 10)),
            "semantic"
        )


    def test_deterministic_claim_first(self):

        self.verify_scenario(
            [
                create_claim(1, True),
                create_claim(2)
            ],
            [2],
            "hybrid"
        )


    def test_deterministic_claim_last(self):

        self.verify_scenario(
            [
                create_claim(1),
                create_claim(2, True)
            ],
            [1],
            "hybrid"
        )


    def test_interleaved_claims(self):

        self.verify_scenario(
            [
                create_claim(1),
                create_claim(2, True),
                create_claim(3),
                create_claim(4, True),
                create_claim(5)
            ],
            [1, 3, 5],
            "hybrid"
        )


    def test_custom_batch_size_one(self):

        self.verify_scenario(
            [
                create_claim(1),
                create_claim(2, True),
                create_claim(3)
            ],
            [1, 3],
            "hybrid",
            batch_size=1
        )


    def test_custom_batch_size_two(self):

        self.verify_scenario(
            [
                create_claim(1),
                create_claim(2, True),
                create_claim(3),
                create_claim(4)
            ],
            [1, 3, 4],
            "hybrid",
            batch_size=2
        )


    def test_reversed_model_assessments(self):

        self.verify_scenario(
            [
                create_claim(1),
                create_claim(2, True),
                create_claim(3),
                create_claim(4)
            ],
            [1, 3, 4],
            "hybrid",
            reverse_order=True
        )


    def test_maximum_claim_count(self):

        claims = [
            create_claim(
                index,
                deterministic=index % 2 == 0
            )
            for index in range(1, MAX_CLAIMS + 1)
        ]

        self.verify_scenario(
            claims,
            list(range(1, MAX_CLAIMS + 1, 2)),
            "hybrid"
        )


    def test_request_reduction(self):

        claims = [
            create_claim(index, index == 5)
            for index in range(1, 6)
        ]

        result = self.verify_scenario(
            claims,
            [1, 2, 3, 4],
            "hybrid"
        )

        self.assertEqual(
            result["llm_request_count"],
            1
        )


# ==========================================================
# SECTION 3: GROUNDING METRICS
# ==========================================================


class TestHybridMetrics(TestHybridVerificationModes):

    # Reuse the scenario helper without inheriting
    # the previous class's test cases.

    pass


# Define the metric suite independently so that
# verification-mode tests are not counted twice.


class TestCombinedMetrics(unittest.TestCase):

    def verify_scenario(self, *args, **kwargs):

        return TestHybridVerificationModes.verify_scenario(
            self,
            *args,
            **kwargs
        )


    def test_all_supported_with_abstention(self):

        result = self.verify_scenario(
            [
                create_claim(1),
                create_claim(2, True),
                create_claim(3)
            ],
            [1, 3],
            "hybrid"
        )

        self.assertEqual(
            result["grounding_coverage"],
            1.0
        )

        self.assertEqual(
            result["applicable_claim_count"],
            2
        )

        self.assertTrue(
            result["all_applicable_claims_supported"]
        )


    def test_all_six_grounding_statuses(self):

        result = self.verify_scenario(
            [
                create_claim(1),
                create_claim(2),
                create_claim(3, True),
                create_claim(4),
                create_claim(5),
                create_claim(6)
            ],
            [1, 2, 4, 5, 6],
            "hybrid",
            statuses={
                1: "supported",
                2: "partially_supported",
                4: "unsupported",
                5: "contradicted",
                6: "unverifiable"
            }
        )

        self.assertEqual(
            result["status_counts"],
            {
                status: 1
                for status in GROUNDING_STATUSES
            }
        )

        self.assertEqual(
            result["applicable_claim_count"],
            5
        )

        self.assertEqual(
            result["grounding_coverage"],
            0.2
        )

        self.assertFalse(
            result["all_applicable_claims_supported"]
        )


    def test_all_not_applicable(self):

        result = self.verify_scenario(
            [
                create_claim(1, True),
                create_claim(2)
            ],
            [2],
            "hybrid",
            statuses={2: "not_applicable"}
        )

        self.assertEqual(
            result["applicable_claim_count"],
            0
        )

        self.assertIsNone(
            result["grounding_coverage"]
        )

        self.assertFalse(
            result["all_applicable_claims_supported"]
        )


    def test_unsupported_with_abstention(self):

        result = self.verify_scenario(
            [
                create_claim(1, True),
                create_claim(2)
            ],
            [2],
            "hybrid",
            statuses={2: "unsupported"}
        )

        self.assertEqual(
            result["grounding_coverage"],
            0.0
        )


    def test_coverage_rounding(self):

        result = self.verify_scenario(
            [
                create_claim(1),
                create_claim(2, True),
                create_claim(3),
                create_claim(4)
            ],
            [1, 3, 4],
            "hybrid",
            statuses={4: "unsupported"}
        )

        self.assertEqual(
            result["grounding_coverage"],
            0.6667
        )


    def test_incomplete_token_usage(self):

        response = create_response([
            create_assessment(2)
        ])

        response["usage"] = None

        with patch(
            LLM_TARGET,
            return_value=response
        ):

            result = verify_hybrid_grounding([
                create_claim(1, True),
                create_claim(2)
            ])

        self.assertFalse(result["usage_complete"])

        self.assertEqual(
            result["usage"],
            {
                "prompt_tokens": None,
                "completion_tokens": None,
                "total_tokens": None
            }
        )

        self.assertEqual(
            result["grounding_coverage"],
            1.0
        )


# ==========================================================
# SECTION 4: INVALID INPUTS
# ==========================================================


class TestInvalidInputs(unittest.TestCase):

    def assert_rejected(
        self,
        claims,
        error,
        batch_size=4
    ):

        with patch(LLM_TARGET) as mock_llm:

            with self.assertRaises(error):

                verify_hybrid_grounding(
                    claims,
                    batch_size=batch_size
                )

            mock_llm.assert_not_called()


    def test_none_claims(self):

        self.assert_rejected(None, TypeError)


    def test_dictionary_claims(self):

        self.assert_rejected({}, TypeError)


    def test_zero_batch_size(self):

        self.assert_rejected(
            [create_claim(1, True)],
            ValueError,
            batch_size=0
        )


    def test_excessive_batch_size(self):

        self.assert_rejected(
            [create_claim(1, True)],
            ValueError,
            batch_size=MAX_BATCH_SIZE + 1
        )


    def test_boolean_batch_size(self):

        self.assert_rejected(
            [create_claim(1, True)],
            TypeError,
            batch_size=True
        )


    def test_excessive_deterministic_claim_count(self):

        self.assert_rejected(
            [
                create_claim(index, True)
                for index in range(1, MAX_CLAIMS + 2)
            ],
            ValueError
        )


    def test_excessive_mixed_claim_count(self):

        self.assert_rejected(
            [
                create_claim(index, index % 2 == 0)
                for index in range(1, MAX_CLAIMS + 2)
            ],
            ValueError
        )


    def test_duplicate_across_partitions(self):

        self.assert_rejected(
            [
                create_claim(1, True),
                create_claim(1)
            ],
            ValueError
        )


    def test_invalid_claim_structure(self):

        self.assert_rejected(
            [create_claim(1, True), None],
            TypeError
        )


    def test_oversized_semantic_prompt(self):

        claim = create_claim(2)

        claim["evidence"][0]["content"] = (
            "A" * MAX_PROMPT_CHARACTERS
        )

        self.assert_rejected(
            [create_claim(1, True), claim],
            GroundingVerificationError
        )


# ==========================================================
# SECTION 5: FAILURE HANDLING
# ==========================================================


class TestHybridFailureHandling(unittest.TestCase):

    def test_provider_failure(self):

        with patch(
            LLM_TARGET,
            side_effect=RuntimeError(
                "Simulated provider failure"
            )
        ) as mock_llm:

            with self.assertRaises(RuntimeError):

                verify_hybrid_grounding([
                    create_claim(1, True),
                    create_claim(2)
                ])

            mock_llm.assert_called_once()


    def test_provider_timeout(self):

        with patch(
            LLM_TARGET,
            side_effect=TimeoutError(
                "Simulated timeout"
            )
        ):

            with self.assertRaises(TimeoutError):

                verify_hybrid_grounding([
                    create_claim(1, True),
                    create_claim(2)
                ])


    def test_truncated_response(self):

        with patch(
            LLM_TARGET,
            return_value=create_response(
                [create_assessment(2)],
                finish_reason="length"
            )
        ):

            with self.assertRaises(
                GroundingVerificationError
            ):

                verify_hybrid_grounding([
                    create_claim(1, True),
                    create_claim(2)
                ])


    def test_invalid_json(self):

        response = create_response([])

        response["answer"] = "{invalid JSON}"

        with patch(
            LLM_TARGET,
            return_value=response
        ):

            with self.assertRaises(
                GroundingResponseError
            ):

                verify_hybrid_grounding([
                    create_claim(1, True),
                    create_claim(2)
                ])


    def test_missing_semantic_assessment(self):

        with patch(
            LLM_TARGET,
            return_value=create_response([])
        ):

            with self.assertRaises(
                GroundingResponseError
            ):

                verify_hybrid_grounding([
                    create_claim(1, True),
                    create_claim(2)
                ])


    def test_deterministic_claim_leaks_into_llm_response(self):

        response = create_response([
            create_assessment(1, "not_applicable"),
            create_assessment(2)
        ])

        with patch(
            LLM_TARGET,
            return_value=response
        ):

            with self.assertRaises(
                GroundingResponseError
            ):

                verify_hybrid_grounding([
                    create_claim(1, True),
                    create_claim(2)
                ])


    def test_later_batch_failure(self):

        claims = [
            create_claim(index, index == 1)
            for index in range(1, 11)
        ]

        responses = [
            create_response([
                create_assessment(index)
                for index in range(2, 6)
            ]),
            create_response(
                [],
                finish_reason="length"
            )
        ]

        with patch(
            LLM_TARGET,
            side_effect=responses
        ) as mock_llm:

            with self.assertRaises(
                GroundingVerificationError
            ):

                verify_hybrid_grounding(claims)

            self.assertEqual(mock_llm.call_count, 2)


    def test_incomplete_semantic_report(self):

        with patch(
            SEMANTIC_TARGET,
            return_value={
                "verification_status": "skipped"
            }
        ):

            with self.assertRaises(
                GroundingVerificationError
            ):

                verify_hybrid_grounding([
                    create_claim(1, True),
                    create_claim(2)
                ])


    def test_failed_semantic_response_validation(self):

        with patch(
            SEMANTIC_TARGET,
            return_value={
                "verification_status": "completed",
                "response_validation_passed": False
            }
        ):

            with self.assertRaises(
                GroundingVerificationError
            ):

                verify_hybrid_grounding([
                    create_claim(1, True),
                    create_claim(2)
                ])


    def test_semantic_verification_not_performed(self):

        with patch(
            SEMANTIC_TARGET,
            return_value={
                "verification_status": "completed",
                "response_validation_passed": True,
                "semantic_verification_performed": False
            }
        ):

            with self.assertRaises(
                GroundingVerificationError
            ):

                verify_hybrid_grounding([
                    create_claim(1, True),
                    create_claim(2)
                ])


    def test_semantic_coverage_mismatch(self):

        with patch(
            SEMANTIC_TARGET,
            return_value={
                "verification_status": "completed",
                "response_validation_passed": True,
                "semantic_verification_performed": True,
                "assessments": []
            }
        ):

            with self.assertRaises(
                GroundingVerificationError
            ):

                verify_hybrid_grounding([
                    create_claim(1, True),
                    create_claim(2)
                ])


# ==========================================================
# SECTION 6: REAL CLAIM MAPPER INTEGRATION
# ==========================================================


class TestMapperIntegration(unittest.TestCase):

    SOURCES = [
        {
            "source_id": "S1",
            "document_id": "document-001",
            "chunk_id": "chunk-001",
            "chunk_index": 0,
            "page_number": 1,
            "content": (
                "Multifactor authentication combines "
                "independent authentication factors."
            )
        }
    ]


    def map_answer(self, answer):

        return map_claims_to_evidence(
            answer=answer,
            sources=self.SOURCES
        )["claims"]


    def test_canonical_abstention(self):

        claims = self.map_answer(
            CANONICAL_ABSTENTION
        )

        with patch(LLM_TARGET) as mock_llm:

            result = verify_hybrid_grounding(claims)

            mock_llm.assert_not_called()

        self.assertEqual(
            result["verification_method"],
            "deterministic"
        )

        self.assertEqual(
            result["status_counts"]["not_applicable"],
            1
        )


    def test_grounded_answer_with_abstention(self):

        claims = self.map_answer(
            "MFA combines independent factors [S1].\n\n"
            + CANONICAL_ABSTENTION
        )

        with patch(
            LLM_TARGET,
            return_value=create_response([
                create_assessment(1)
            ])
        ) as mock_llm:

            result = verify_hybrid_grounding(claims)

            mock_llm.assert_called_once()

            prompt = mock_llm.call_args.kwargs[
                "user_prompt"
            ]

            self.assertNotIn(
                CANONICAL_ABSTENTION,
                prompt
            )

        self.assertEqual(
            result["verification_method"],
            "hybrid"
        )

        self.assertEqual(
            result["assessment_methods"],
            {
                "C1": "semantic",
                "C2": "deterministic"
            }
        )

        self.assertEqual(
            result["grounding_coverage"],
            1.0
        )


    def test_abstention_with_unsupported_fact(self):

        claims = self.map_answer(
            CANONICAL_ABSTENTION
            + "\nMFA prevents every cyberattack."
        )

        with patch(
            LLM_TARGET,
            return_value=create_response([
                create_assessment(2, "unsupported")
            ])
        ):

            result = verify_hybrid_grounding(claims)

        self.assertEqual(
            result["assessment_methods"],
            {
                "C1": "deterministic",
                "C2": "semantic"
            }
        )

        self.assertEqual(
            result["grounding_coverage"],
            0.0
        )

        self.assertFalse(
            result["all_applicable_claims_supported"]
        )


    def test_cited_abstention_requires_semantic_verification(self):

        claims = self.map_answer(
            CANONICAL_ABSTENTION.rstrip(".")
            + " [S1]."
        )

        with patch(
            LLM_TARGET,
            return_value=create_response([
                create_assessment(1, "not_applicable")
            ])
        ) as mock_llm:

            result = verify_hybrid_grounding(claims)

            mock_llm.assert_called_once()

        self.assertEqual(
            result["verification_method"],
            "semantic"
        )

        self.assertEqual(
            result["deterministic_claim_count"],
            0
        )


    def test_invalid_cited_abstention_requires_semantic_verification(self):

        claims = self.map_answer(
            CANONICAL_ABSTENTION.rstrip(".")
            + " [S99]."
        )

        with patch(
            LLM_TARGET,
            return_value=create_response([
                create_assessment(1, "unsupported")
            ])
        ) as mock_llm:

            result = verify_hybrid_grounding(claims)

            mock_llm.assert_called_once()

        self.assertEqual(
            result["deterministic_claim_count"],
            0
        )


    def test_heading_requires_semantic_verification(self):

        claims = self.map_answer(
            "## Authentication"
        )

        with patch(
            LLM_TARGET,
            return_value=create_response([
                create_assessment(1, "not_applicable")
            ])
        ):

            result = verify_hybrid_grounding(claims)

        self.assertEqual(
            result["verification_method"],
            "semantic"
        )


# ==========================================================
# TEST EXECUTION
# ==========================================================


if __name__ == "__main__":

    print("=" * 75)
    print("HYBRID GROUNDING VERIFIER TESTS")
    print("=" * 75)

    loader = unittest.TestLoader()

    suite = unittest.TestSuite()

    test_classes = [
        TestAssessmentMerging,
        TestHybridVerificationModes,
        TestCombinedMetrics,
        TestInvalidInputs,
        TestHybridFailureHandling,
        TestMapperIntegration
    ]

    for test_class in test_classes:

        suite.addTests(
            loader.loadTestsFromTestCase(
                test_class
            )
        )

    total_tests = suite.countTestCases()

    print("Total test cases:", total_tests)

    runner = unittest.TextTestRunner(
        verbosity=2
    )

    with patch(
        "app.generation.llm_client.get_groq_client",
        side_effect=AssertionError(
            "Unexpected external API request."
        )
    ) as external_client:

        result = runner.run(suite)

        external_client.assert_not_called()

    passed = (
        result.testsRun
        - len(result.failures)
        - len(result.errors)
        - len(result.skipped)
    )

    print("\n" + "=" * 75)

    print(
        f"Tests passed: {passed}/{total_tests}"
    )

    print("Failures:", len(result.failures))

    print("Errors:", len(result.errors))

    print("Actual external API requests: 0")

    if result.wasSuccessful():

        print(
            "All hybrid grounding verifier tests passed."
        )

    print("=" * 75)

    if not result.wasSuccessful():

        raise SystemExit(1)
