
import json
import logging
import unittest
import httpx

from copy import deepcopy
from unittest.mock import patch

from groq import (
    APIConnectionError,
    APITimeoutError,
    APIStatusError,
    RateLimitError
)

from app.generation.verification_service import (
    verify_generated_answer,
    classify_verification_failure
)

from app.generation.verification_decision import (
    VERIFICATION_FAILURE_RESPONSE,
    build_decision
)

from app.generation.deterministic_grounding import (
    CANONICAL_ABSTENTION
)

from app.generation.grounding_verifier import (
    GroundingVerificationError
)

from app.generation.grounding_response_parser import (
    GroundingResponseError
)

from test_verification_decision import (
    create_generation,
    create_grounding_report,
    SUPPORTED_ANSWER
)


LLM_TARGET = (
    "app.generation.grounding_verifier."
    "generate_llm_response"
)

HYBRID_TARGET = (
    "app.generation.verification_service."
    "verify_hybrid_grounding"
)

DECISION_TARGET = (
    "app.generation.verification_service."
    "evaluate_verification_decision"
)

MAPPING_TARGET = (
    "app.generation.verification_service."
    "map_claims_to_evidence"
)

SNAPSHOT_TARGET = (
    "app.generation.verification_service."
    "deepcopy"
)

LOGGER_NAME = (
    "app.generation.verification_service"
)


# ==========================================================
# TEST FIXTURES
# ==========================================================


def create_assessment(
    claim_id="C1",
    status="supported",
    source_id="S1"
):

    return {
        "claim_id": claim_id,
        "grounding_status": status,
        "reasoning": (
            f"Mock assessment for {claim_id}."
        ),
        "supporting_source_ids": (
            [source_id]
            if status in {
                "supported",
                "partially_supported"
            }
            else []
        ),
        "contradicting_source_ids": (
            [source_id]
            if status == "contradicted"
            else []
        )
    }


def create_llm_response(
    assessments=None,
    finish_reason="stop"
):

    if assessments is None:

        assessments = [
            create_assessment()
        ]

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


def create_http_request():

    return httpx.Request(
        "POST",
        "https://example.invalid/mock"
    )


def create_http_response(status_code):

    return httpx.Response(
        status_code=status_code,
        request=create_http_request()
    )


def create_rate_limit_error():

    return RateLimitError(
        "Simulated rate limit",
        response=create_http_response(429),
        body=None
    )


def create_api_status_error():

    return APIStatusError(
        "Simulated provider error",
        response=create_http_response(500),
        body=None
    )


# ==========================================================
# SHARED ASSERTIONS
# ==========================================================


class ServiceTestCase(unittest.TestCase):

    def assert_rejected(self, result):

        self.assertEqual(
            result["decision"],
            "rejected"
        )

        self.assertFalse(
            result["verification_passed"]
        )

        self.assertFalse(
            result["answer_release_allowed"]
        )

        self.assertFalse(
            result["is_abstention"]
        )

        self.assertEqual(
            result["final_answer"],
            VERIFICATION_FAILURE_RESPONSE
        )


    def assert_failed(
        self,
        result,
        failure_code,
        failure_stage,
        grounding_attempted
    ):

        self.assert_rejected(result)

        self.assertEqual(
            result["execution_status"],
            "failed"
        )

        self.assertEqual(
            result["failure_code"],
            failure_code
        )

        self.assertEqual(
            result["failure_stage"],
            failure_stage
        )

        self.assertEqual(
            result["reasons"],
            [failure_code]
        )

        self.assertIsNone(
            result["grounding_report"]
        )

        self.assertFalse(
            result["grounding_completed"]
        )

        self.assertEqual(
            result["grounding_attempted"],
            grounding_attempted
        )

        self.assertIsNone(
            result["grounding_coverage"]
        )

        self.assertGreaterEqual(
            result["latency_seconds"],
            0
        )


    def assert_preliminary_rejection(
        self,
        generation,
        expected_reason
    ):

        with patch(HYBRID_TARGET) as mock_hybrid:

            result = verify_generated_answer(
                generation
            )

            mock_hybrid.assert_not_called()

        self.assert_rejected(result)

        self.assertEqual(
            result["execution_status"],
            "completed"
        )

        self.assertIn(
            expected_reason,
            result["reasons"]
        )

        self.assertFalse(
            result["grounding_attempted"]
        )

        self.assertFalse(
            result["grounding_completed"]
        )

        self.assertIsNone(
            result["grounding_report"]
        )

        self.assertIsNone(
            result["failure_code"]
        )

        return result


    def simulate_provider_failure(
        self,
        error,
        expected_code
    ):

        with patch(
            LLM_TARGET,
            side_effect=error
        ) as mock_llm:

            with self.assertLogs(
                LOGGER_NAME,
                level=logging.ERROR
            ):

                result = verify_generated_answer(
                    create_generation()
                )

            mock_llm.assert_called_once()

        self.assert_failed(
            result,
            expected_code,
            "hybrid_grounding",
            True
        )

        return result


# ==========================================================
# SECTION 1: SUCCESSFUL VERIFICATION
# ==========================================================


class TestSuccessfulVerification(ServiceTestCase):

    def test_single_supported_claim(self):

        generation = create_generation()

        with patch(
            LLM_TARGET,
            return_value=create_llm_response()
        ) as mock_llm:

            result = verify_generated_answer(
                generation
            )

            mock_llm.assert_called_once()

        self.assertEqual(
            result["execution_status"],
            "completed"
        )

        self.assertEqual(
            result["decision"],
            "accepted"
        )

        self.assertTrue(
            result["verification_passed"]
        )

        self.assertTrue(
            result["answer_release_allowed"]
        )

        self.assertEqual(
            result["final_answer"],
            generation["answer"]
        )

        self.assertTrue(
            result["grounding_attempted"]
        )

        self.assertTrue(
            result["grounding_completed"]
        )

        self.assertEqual(
            result["grounding_coverage"],
            1.0
        )

        self.assertIsNone(
            result["failure_code"]
        )

        self.assertIsNone(
            result["failure_stage"]
        )



    def test_complete_supporting_citation_coverage(self):

        generation = create_generation(
            "MFA combines independent "
            "authentication factors [S1][S2]."
        )

        generation["sources"][1]["content"] = (
            "Multifactor authentication requires "
            "multiple independent authentication factors."
        )

        assessment = create_assessment("C1")

        assessment["supporting_source_ids"] = [
            "S1",
            "S2"
        ]

        response = create_llm_response([
            assessment
        ])

        with patch(
            LLM_TARGET,
            return_value=response
        ) as mock_llm:

            result = verify_generated_answer(
                generation
            )

            mock_llm.assert_called_once()

        self.assertEqual(
            result["execution_status"],
            "completed"
        )

        self.assertEqual(
            result["decision"],
            "accepted"
        )

        self.assertIs(
            result["verification_passed"],
            True
        )

        self.assertIs(
            result["answer_release_allowed"],
            True
        )

        self.assertEqual(
            result["grounding_coverage"],
            1.0
        )

        self.assertEqual(
            result["final_answer"],
            generation["answer"]
        )

        self.assertEqual(
            result["blocked_claims"],
            []
        )



    def test_multiple_supported_claims(self):

        generation = create_generation(
            SUPPORTED_ANSWER
            + "\nPassword reuse increases "
            "security risks [S2]."
        )

        response = create_llm_response([
            create_assessment("C1"),
            create_assessment(
                "C2",
                source_id="S2"
            )
        ])

        with patch(
            LLM_TARGET,
            return_value=response
        ) as mock_llm:

            result = verify_generated_answer(
                generation
            )

            mock_llm.assert_called_once()

        self.assertEqual(
            result["decision"],
            "accepted"
        )

        self.assertEqual(
            result["grounding_report"][
                "assessment_count"
            ],
            2
        )



    def test_mixed_abstention_preliminary_rejection(self):

        generation = create_generation(
            SUPPORTED_ANSWER
            + "\n\n"
            + CANONICAL_ABSTENTION
        )

        with patch(LLM_TARGET) as mock_llm:

            result = self.assert_preliminary_rejection(
                generation,
                "mixed_abstention_response"
            )

            mock_llm.assert_not_called()

        self.assertIsNone(
            result["grounding_coverage"]
        )

        self.assertEqual(
            result["blocked_claims"],
            []
        )

        self.assertEqual(
            result["reasons"],
            ["mixed_abstention_response"]
        )

        self.assertIsNone(
            result["failure_stage"]
        )



    def test_custom_batch_size(self):

        generation = create_generation(
            SUPPORTED_ANSWER
            + "\nPassword reuse increases "
            "security risks [S2]."
        )

        responses = [
            create_llm_response([
                create_assessment("C1")
            ]),
            create_llm_response([
                create_assessment(
                    "C2",
                    source_id="S2"
                )
            ])
        ]

        with patch(
            LLM_TARGET,
            side_effect=responses
        ) as mock_llm:

            result = verify_generated_answer(
                generation,
                batch_size=1
            )

            self.assertEqual(
                mock_llm.call_count,
                2
            )

        self.assertEqual(
            result["decision"],
            "accepted"
        )

        self.assertEqual(
            result["grounding_report"][
                "batch_count"
            ],
            2
        )


    def test_usage_metadata_preserved(self):

        with patch(
            LLM_TARGET,
            return_value=create_llm_response()
        ):

            result = verify_generated_answer(
                create_generation()
            )

        self.assertEqual(
            result["grounding_report"]["usage"],
            {
                "prompt_tokens": 500,
                "completion_tokens": 200,
                "total_tokens": 700
            }
        )


    def test_input_not_mutated(self):

        generation = create_generation()

        original = deepcopy(generation)

        with patch(
            LLM_TARGET,
            return_value=create_llm_response()
        ):

            verify_generated_answer(generation)

        self.assertEqual(
            generation,
            original
        )


    def test_json_serializable_result(self):

        with patch(
            LLM_TARGET,
            return_value=create_llm_response()
        ):

            result = verify_generated_answer(
                create_generation()
            )

        self.assertEqual(
            json.loads(json.dumps(result)),
            result
        )


    def test_latency_metadata(self):

        with patch(
            LLM_TARGET,
            return_value=create_llm_response()
        ):

            result = verify_generated_answer(
                create_generation()
            )

        self.assertGreaterEqual(
            result["latency_seconds"],
            0
        )

        self.assertGreaterEqual(
            result["latency_seconds"],
            result["grounding_report"][
                "latency_seconds"
            ]
        )


# ==========================================================
# SECTION 2: PRELIMINARY VALIDATION
# ==========================================================


class TestPreliminaryValidation(ServiceTestCase):

    def test_empty_answer(self):

        self.assert_preliminary_rejection(
            create_generation(answer=""),
            "empty_answer"
        )



    def test_mixed_abstention_whitespace_variation(self):

        modified_abstention = "  \n  ".join(
            CANONICAL_ABSTENTION.split()
        )

        generation = create_generation(
            SUPPORTED_ANSWER
            + "\n\n"
            + modified_abstention
        )

        with patch(LLM_TARGET) as mock_llm:

            result = self.assert_preliminary_rejection(
                generation,
                "mixed_abstention_response"
            )

            mock_llm.assert_not_called()

        self.assertIsNone(
            result["grounding_coverage"]
        )

        self.assertEqual(
            result["blocked_claims"],
            []
        )



    def test_whitespace_answer(self):

        self.assert_preliminary_rejection(
            create_generation(answer=" \n "),
            "empty_answer"
        )


    def test_incomplete_generation(self):

        self.assert_preliminary_rejection(
            create_generation(
                status="incomplete",
                finish_reason="length"
            ),
            "incomplete_generation"
        )


    def test_invalid_generation_status(self):

        self.assert_preliminary_rejection(
            create_generation(status="unknown"),
            "invalid_generation_status"
        )


    def test_unsuccessful_finish(self):

        self.assert_preliminary_rejection(
            create_generation(
                finish_reason="length"
            ),
            "unsuccessful_generation_finish"
        )


    def test_missing_citations(self):

        self.assert_preliminary_rejection(
            create_generation(
                "MFA combines independent factors."
            ),
            "citation_validation_failed"
        )


    def test_fabricated_citation(self):

        self.assert_preliminary_rejection(
            create_generation(
                "MFA combines factors [S99]."
            ),
            "invalid_source_ids"
        )


    def test_malformed_citation(self):

        self.assert_preliminary_rejection(
            create_generation(
                "MFA combines factors [S1][Sx]."
            ),
            "malformed_citations"
        )


    def test_unassociated_citation(self):

        self.assert_preliminary_rejection(
            create_generation(
                "[S2]\n\n" + SUPPORTED_ANSWER
            ),
            "unassociated_citations"
        )


    def test_citation_only_answer(self):

        self.assert_preliminary_rejection(
            create_generation("[S1]"),
            "no_claim_candidates"
        )


    def test_citations_without_sources(self):

        self.assert_preliminary_rejection(
            create_generation(sources=[]),
            "invalid_source_ids"
        )


    def test_invalid_abstention(self):

        self.assert_preliminary_rejection(
            create_generation(
                CANONICAL_ABSTENTION
                + "\nMFA prevents every attack.",
                status="insufficient_context"
            ),
            "invalid_abstention_response"
        )


# ==========================================================
# SECTION 3: ABSTENTION HANDLING
# ==========================================================


class TestAbstentionHandling(ServiceTestCase):

    def check_abstention(self, generation):

        with patch(HYBRID_TARGET) as mock_hybrid:

            result = verify_generated_answer(
                generation
            )

            mock_hybrid.assert_not_called()

        self.assertEqual(
            result["execution_status"],
            "completed"
        )

        self.assertEqual(
            result["decision"],
            "abstained"
        )

        self.assertTrue(
            result["is_abstention"]
        )

        self.assertFalse(
            result["verification_passed"]
        )

        self.assertFalse(
            result["answer_release_allowed"]
        )

        self.assertEqual(
            result["final_answer"],
            CANONICAL_ABSTENTION
        )

        self.assertFalse(
            result["grounding_attempted"]
        )

        self.assertFalse(
            result["grounding_completed"]
        )

        self.assertIsNone(
            result["grounding_report"]
        )

        self.assertIsNone(
            result["failure_code"]
        )

        self.assertIsNone(
            result["grounding_coverage"]
        )


    def test_empty_retrieval(self):

        self.check_abstention(
            create_generation(
                CANONICAL_ABSTENTION,
                status="insufficient_context",
                finish_reason=None,
                sources=[]
            )
        )


    def test_llm_generated_abstention(self):

        self.check_abstention(
            create_generation(
                CANONICAL_ABSTENTION,
                status="insufficient_context"
            )
        )


    def test_whitespace_normalized_abstention(self):

        self.check_abstention(
            create_generation(
                "\n "
                + CANONICAL_ABSTENTION.replace(
                    " ",
                    "  "
                )
                + "\n",
                status="insufficient_context"
            )
        )


# ==========================================================
# SECTION 4: GROUNDING POLICY REJECTIONS
# ==========================================================


class TestGroundingRejections(ServiceTestCase):

    def check_grounding_rejection(
        self,
        status,
        expected_reason
    ):

        response = create_llm_response([
            create_assessment(status=status)
        ])

        with patch(
            LLM_TARGET,
            return_value=response
        ) as mock_llm:

            result = verify_generated_answer(
                create_generation()
            )

            mock_llm.assert_called_once()

        self.assert_rejected(result)

        self.assertEqual(
            result["execution_status"],
            "completed"
        )

        self.assertTrue(
            result["grounding_attempted"]
        )

        self.assertTrue(
            result["grounding_completed"]
        )

        self.assertIsNone(
            result["failure_code"]
        )

        self.assertIn(
            expected_reason,
            result["reasons"]
        )



    def test_incomplete_supporting_citation_coverage(self):

        generation = create_generation(
            "MFA combines independent "
            "authentication factors [S1][S2]."
        )

        assessment = create_assessment("C1")

        assessment["supporting_source_ids"] = [
            "S1"
        ]

        response = create_llm_response([
            assessment
        ])

        with patch(
            LLM_TARGET,
            return_value=response
        ) as mock_llm:

            result = verify_generated_answer(
                generation
            )

            mock_llm.assert_called_once()

        self.assert_rejected(result)

        self.assertEqual(
            result["execution_status"],
            "completed"
        )

        self.assertIn(
            "unsupported_additional_citations",
            result["reasons"]
        )

        self.assertIs(
            result["grounding_attempted"],
            True
        )

        self.assertIs(
            result["grounding_completed"],
            True
        )

        self.assertEqual(
            result["grounding_coverage"],
            1.0
        )

        self.assertEqual(
            len(result["blocked_claims"]),
            1
        )

        self.assertIsNone(
            result["failure_code"]
        )



    def test_unsupported_claim(self):

        self.check_grounding_rejection(
            "unsupported",
            "grounding_unsupported"
        )


    def test_partially_supported_claim(self):

        self.check_grounding_rejection(
            "partially_supported",
            "grounding_partially_supported"
        )


    def test_contradicted_claim(self):

        self.check_grounding_rejection(
            "contradicted",
            "grounding_contradicted"
        )


    def test_unverifiable_claim(self):

        self.check_grounding_rejection(
            "unverifiable",
            "grounding_unverifiable"
        )


    def test_semantic_exemption(self):

        self.check_grounding_rejection(
            "not_applicable",
            "unconfirmed_semantic_exemption"
        )



    def test_unsupported_fact_with_abstention(self):

        generation = create_generation(
            SUPPORTED_ANSWER
            + "\n"
            + CANONICAL_ABSTENTION
            + "\nMFA prevents every attack."
        )

        with patch(LLM_TARGET) as mock_llm:

            result = self.assert_preliminary_rejection(
                generation,
                "mixed_abstention_response"
            )

            mock_llm.assert_not_called()

        self.assertIsNone(
            result["grounding_coverage"]
        )

        self.assertEqual(
            result["blocked_claims"],
            []
        )

        self.assertEqual(
            result["reasons"],
            ["mixed_abstention_response"]
        )



# ==========================================================
# SECTION 5: PROVIDER FAILURES
# ==========================================================


class TestProviderFailures(ServiceTestCase):

    def test_provider_timeout(self):

        self.simulate_provider_failure(
            APITimeoutError(
                request=create_http_request()
            ),
            "verification_provider_timeout"
        )


    def test_provider_rate_limit(self):

        self.simulate_provider_failure(
            create_rate_limit_error(),
            "verification_provider_rate_limit"
        )


    def test_provider_connection_error(self):

        self.simulate_provider_failure(
            APIConnectionError(
                request=create_http_request()
            ),
            "verification_provider_connection_error"
        )


    def test_provider_api_status_error(self):

        self.simulate_provider_failure(
            create_api_status_error(),
            "verification_provider_api_error"
        )


    def test_unexpected_provider_error(self):

        self.simulate_provider_failure(
            RuntimeError("Simulated failure"),
            "internal_verification_error"
        )


    def test_no_automatic_retry(self):

        with patch(
            LLM_TARGET,
            side_effect=create_rate_limit_error()
        ) as mock_llm:

            with self.assertLogs(
                LOGGER_NAME,
                level=logging.ERROR
            ):

                result = verify_generated_answer(
                    create_generation()
                )

            self.assertEqual(
                mock_llm.call_count,
                1
            )

        self.assert_rejected(result)


# ==========================================================
# SECTION 6: INVALID LLM RESPONSES
# ==========================================================


class TestInvalidLLMResponses(ServiceTestCase):

    def check_invalid_response(
        self,
        response,
        expected_code
    ):

        with patch(
            LLM_TARGET,
            return_value=response
        ):

            with self.assertLogs(
                LOGGER_NAME,
                level=logging.ERROR
            ):

                result = verify_generated_answer(
                    create_generation()
                )

        self.assert_failed(
            result,
            expected_code,
            "hybrid_grounding",
            True
        )


    def test_invalid_json(self):

        response = create_llm_response()

        response["answer"] = "{invalid JSON}"

        self.check_invalid_response(
            response,
            "invalid_grounding_response"
        )


    def test_truncated_response(self):

        self.check_invalid_response(
            create_llm_response(
                finish_reason="length"
            ),
            "grounding_verification_failed"
        )


    def test_missing_assessment(self):

        self.check_invalid_response(
            create_llm_response([]),
            "invalid_grounding_response"
        )


    def test_duplicate_assessment(self):

        self.check_invalid_response(
            create_llm_response([
                create_assessment(),
                create_assessment()
            ]),
            "invalid_grounding_response"
        )


    def test_unknown_claim_identifier(self):

        self.check_invalid_response(
            create_llm_response([
                create_assessment("C99")
            ]),
            "invalid_grounding_response"
        )


    def test_fabricated_supporting_source(self):

        self.check_invalid_response(
            create_llm_response([
                create_assessment(
                    source_id="S99"
                )
            ]),
            "invalid_grounding_response"
        )


    def test_unknown_grounding_status(self):

        self.check_invalid_response(
            create_llm_response([
                create_assessment(
                    status="unknown"
                )
            ]),
            "invalid_grounding_response"
        )


    def test_later_batch_failure(self):

        generation = create_generation(
            "\n".join(
                [SUPPORTED_ANSWER] * 9
            )
        )

        responses = [
            create_llm_response([
                create_assessment(
                    f"C{index}"
                )
                for index in range(1, 5)
            ]),
            create_llm_response(
                [],
                finish_reason="length"
            )
        ]

        with patch(
            LLM_TARGET,
            side_effect=responses
        ) as mock_llm:

            with self.assertLogs(
                LOGGER_NAME,
                level=logging.ERROR
            ):

                result = verify_generated_answer(
                    generation
                )

            self.assertEqual(
                mock_llm.call_count,
                2
            )

        self.assert_failed(
            result,
            "grounding_verification_failed",
            "hybrid_grounding",
            True
        )


# ==========================================================
# SECTION 7: INTERNAL FAILURE BOUNDARIES
# ==========================================================


class TestInternalFailures(ServiceTestCase):

    def check_internal_failure(
        self,
        generation,
        expected_stage,
        expected_code="invalid_verification_input",
        batch_size=4,
        grounding_attempted=False
    ):

        with patch(LLM_TARGET) as mock_llm:

            with self.assertLogs(
                LOGGER_NAME,
                level=logging.ERROR
            ):

                result = verify_generated_answer(
                    generation,
                    batch_size=batch_size
                )

            mock_llm.assert_not_called()

        self.assert_failed(
            result,
            expected_code,
            expected_stage,
            grounding_attempted
        )


    def test_invalid_generation_type(self):

        self.check_internal_failure(
            None,
            "preliminary_validation"
        )


    def test_missing_answer_field(self):

        generation = create_generation()

        del generation["answer"]

        self.check_internal_failure(
            generation,
            "preliminary_validation"
        )


    def test_invalid_answer_type(self):

        generation = create_generation()

        generation["answer"] = 123

        self.check_internal_failure(
            generation,
            "preliminary_validation"
        )


    def test_invalid_sources_type(self):

        generation = create_generation()

        generation["sources"] = {}

        self.check_internal_failure(
            generation,
            "preliminary_validation"
        )


    def test_duplicate_source_identifiers(self):

        generation = create_generation()

        generation["sources"].append(
            deepcopy(generation["sources"][0])
        )

        self.check_internal_failure(
            generation,
            "preliminary_validation"
        )


    def test_invalid_batch_size(self):

        self.check_internal_failure(
            create_generation(),
            "hybrid_grounding",
            batch_size=0,
            grounding_attempted=True
        )


    def test_snapshot_failure(self):

        with patch(
            SNAPSHOT_TARGET,
            side_effect=RuntimeError(
                "Simulated snapshot failure"
            )
        ):

            self.check_internal_failure(
                create_generation(),
                "input_snapshot",
                "internal_verification_error"
            )


    def test_preliminary_decision_failure(self):

        with patch(
            DECISION_TARGET,
            side_effect=RuntimeError(
                "Simulated preliminary failure"
            )
        ):

            self.check_internal_failure(
                create_generation(),
                "preliminary_validation",
                "internal_verification_error"
            )


    def test_claim_mapping_failure(self):

        with patch(
            MAPPING_TARGET,
            side_effect=RuntimeError(
                "Simulated mapping failure"
            )
        ):

            self.check_internal_failure(
                create_generation(),
                "claim_evidence_mapping",
                "internal_verification_error"
            )


    def test_final_decision_failure(self):

        preliminary = build_decision(
            decision="rejected",
            answer=SUPPORTED_ANSWER,
            reasons=["missing_grounding_report"]
        )

        with patch(
            DECISION_TARGET,
            side_effect=[
                preliminary,
                RuntimeError(
                    "Simulated final decision failure"
                )
            ]
        ):

            with patch(
                LLM_TARGET,
                return_value=create_llm_response()
            ) as mock_llm:

                with self.assertLogs(
                    LOGGER_NAME,
                    level=logging.ERROR
                ):

                    result = verify_generated_answer(
                        create_generation()
                    )

                mock_llm.assert_called_once()

        self.assert_failed(
            result,
            "internal_verification_error",
            "final_decision",
            True
        )


    def test_preliminary_acceptance_guard(self):

        invalid_preliminary = build_decision(
            decision="accepted",
            answer=SUPPORTED_ANSWER,
            reasons=["incorrect_acceptance"]
        )

        with patch(
            DECISION_TARGET,
            return_value=invalid_preliminary
        ):

            self.check_internal_failure(
                create_generation(),
                "preliminary_validation",
                "grounding_verification_failed"
            )


# ==========================================================
# SECTION 8: REPORT INTEGRITY AND DATA SAFETY
# ==========================================================


class TestReportAndDataSafety(ServiceTestCase):

    def test_missing_grounding_report(self):

        with patch(
            HYBRID_TARGET,
            return_value=None
        ):

            result = verify_generated_answer(
                create_generation()
            )

        self.assert_rejected(result)

        self.assertIn(
            "missing_grounding_report",
            result["reasons"]
        )

        self.assertFalse(
            result["grounding_completed"]
        )



    def test_boolean_grounding_metric_rejected(self):

        from test_verification_decision import (
            create_grounding_report
        )

        generation = create_generation()

        grounding = create_grounding_report(
            generation
        )

        grounding["grounding_coverage"] = True

        with patch(
            HYBRID_TARGET,
            return_value=grounding
        ) as mock_hybrid:

            result = verify_generated_answer(
                generation
            )

            mock_hybrid.assert_called_once()

        self.assert_rejected(result)

        self.assertEqual(
            result["execution_status"],
            "completed"
        )

        self.assertIn(
            "grounding_metric_mismatch:grounding_coverage",
            result["reasons"]
        )

        self.assertIsNone(
            result["failure_code"]
        )



    def test_tampered_grounding_metrics(self):

        generation = create_generation()

        report = create_grounding_report(
            generation
        )

        report["supported_claim_count"] = 99

        with patch(
            HYBRID_TARGET,
            return_value=report
        ):

            result = verify_generated_answer(
                generation
            )

        self.assert_rejected(result)

        self.assertIn(
            "grounding_metric_mismatch:"
            "supported_claim_count",
            result["reasons"]
        )


    def test_snapshot_isolation(self):

        generation = create_generation()

        original_answer = generation["answer"]

        def mutate_original(**kwargs):

            generation["answer"] = (
                "Changed external answer."
            )

            generation["sources"][0]["content"] = (
                "Changed external evidence."
            )

            return create_llm_response()

        with patch(
            LLM_TARGET,
            side_effect=mutate_original
        ):

            result = verify_generated_answer(
                generation
            )

        self.assertEqual(
            result["decision"],
            "accepted"
        )

        self.assertEqual(
            result["final_answer"],
            original_answer
        )


    def test_sensitive_exception_not_logged(self):

        secret_marker = (
            "SYNTHETIC_SECRET_MARKER_12345"
        )

        with patch(
            LLM_TARGET,
            side_effect=RuntimeError(
                secret_marker
            )
        ):

            with self.assertLogs(
                LOGGER_NAME,
                level=logging.ERROR
            ) as captured:

                result = verify_generated_answer(
                    create_generation()
                )

        self.assertNotIn(
            secret_marker,
            "\n".join(captured.output)
        )

        self.assertNotIn(
            secret_marker,
            json.dumps(result)
        )

        self.assert_rejected(result)


    def test_original_answer_not_released_on_failure(self):

        marker = (
            "UNVERIFIED_PRIVATE_ANSWER_MARKER"
        )

        generation = create_generation(
            marker + " [S1]."
        )

        with patch(
            LLM_TARGET,
            side_effect=RuntimeError(
                "Simulated failure"
            )
        ):

            with self.assertLogs(
                LOGGER_NAME,
                level=logging.ERROR
            ):

                result = verify_generated_answer(
                    generation
                )

        self.assertNotIn(
            marker,
            result["final_answer"]
        )

        self.assertNotIn(
            marker,
            json.dumps(result)
        )

        self.assert_rejected(result)


# ==========================================================
# SECTION 9: FAILURE CLASSIFICATION
# ==========================================================


class TestFailureClassification(unittest.TestCase):

    def test_timeout_classification(self):

        self.assertEqual(
            classify_verification_failure(
                APITimeoutError(
                    request=create_http_request()
                )
            ),
            "verification_provider_timeout"
        )


    def test_rate_limit_classification(self):

        self.assertEqual(
            classify_verification_failure(
                create_rate_limit_error()
            ),
            "verification_provider_rate_limit"
        )


    def test_connection_error_classification(self):

        self.assertEqual(
            classify_verification_failure(
                APIConnectionError(
                    request=create_http_request()
                )
            ),
            "verification_provider_connection_error"
        )


    def test_api_status_classification(self):

        self.assertEqual(
            classify_verification_failure(
                create_api_status_error()
            ),
            "verification_provider_api_error"
        )


    def test_grounding_response_classification(self):

        self.assertEqual(
            classify_verification_failure(
                GroundingResponseError(
                    "Invalid response"
                )
            ),
            "invalid_grounding_response"
        )


    def test_grounding_verification_classification(self):

        self.assertEqual(
            classify_verification_failure(
                GroundingVerificationError(
                    "Verification failed"
                )
            ),
            "grounding_verification_failed"
        )


    def test_invalid_input_classification(self):

        for error in [
            TypeError("Invalid type"),
            ValueError("Invalid value"),
            KeyError("Missing field")
        ]:

            with self.subTest(error=type(error)):

                self.assertEqual(
                    classify_verification_failure(
                        error
                    ),
                    "invalid_verification_input"
                )


    def test_unknown_exception_classification(self):

        self.assertEqual(
            classify_verification_failure(
                RuntimeError("Unknown failure")
            ),
            "internal_verification_error"
        )


# ==========================================================
# TEST EXECUTION
# ==========================================================


if __name__ == "__main__":

    print("=" * 75)

    print(
        "VERIFICATION SERVICE AND "
        "FAILURE HANDLING TESTS"
    )

    print("=" * 75)

    loader = unittest.TestLoader()

    suite = unittest.TestSuite()

    test_classes = [
        TestSuccessfulVerification,
        TestPreliminaryValidation,
        TestAbstentionHandling,
        TestGroundingRejections,
        TestProviderFailures,
        TestInvalidLLMResponses,
        TestInternalFailures,
        TestReportAndDataSafety,
        TestFailureClassification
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
            "All verification service and "
            "failure handling tests passed."
        )

    print("=" * 75)

    if not result.wasSuccessful():

        raise SystemExit(1)
