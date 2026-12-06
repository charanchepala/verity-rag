
import json
import unittest

from copy import deepcopy
from unittest.mock import patch, MagicMock

from app.rag.pipeline import (
    enforce_release_policy,
    calculate_total_usage,
    run_rag_pipeline
)

from app.generation.constants import (
    CANONICAL_ABSTENTION
)

from app.generation.verification_decision import (
    VERIFICATION_FAILURE_RESPONSE
)

from app.generation.verification_service import (
    verify_generated_answer
)

from test_verification_decision import (
    create_generation,
    SUPPORTED_ANSWER
)

from test_verification_service import (
    create_llm_response,
    LLM_TARGET
)

from test_verified_rag_pipeline import (
    RETRIEVED_CHUNKS,
    GENERATION_USAGE,
    QUESTION,
    create_generation_response
)


# ==========================================================
# TEST FIXTURES
# ==========================================================


def create_accepted_result(generation=None):

    if generation is None:

        generation = create_generation()

    with patch(
        LLM_TARGET,
        return_value=create_llm_response()
    ):

        result = verify_generated_answer(
            generation
        )

    if result["decision"] != "accepted":

        raise AssertionError(
            "Accepted fixture creation failed."
        )

    return result


def create_abstained_result():

    generation = create_generation(
        answer=CANONICAL_ABSTENTION,
        status="insufficient_context"
    )

    result = verify_generated_answer(
        generation
    )

    return generation, result


def create_rejected_result():

    generation = create_generation(
        answer="Invalid citation [S99]."
    )

    result = verify_generated_answer(
        generation
    )

    return generation, result


# ==========================================================
# SHARED ASSERTIONS
# ==========================================================


class ReleaseGuardTestCase(unittest.TestCase):

    def assert_guard_failure(self, result):

        self.assertEqual(
            result["execution_status"],
            "failed"
        )

        self.assertEqual(
            result["decision"],
            "rejected"
        )

        self.assertIs(
            result["answer_release_allowed"],
            False
        )

        self.assertIs(
            result["verification_passed"],
            False
        )

        self.assertIs(
            result["is_abstention"],
            False
        )

        self.assertEqual(
            result["final_answer"],
            VERIFICATION_FAILURE_RESPONSE
        )

        self.assertEqual(
            result["failure_code"],
            "inconsistent_verification_result"
        )

        self.assertEqual(
            result["failure_stage"],
            "pipeline_release_guard"
        )

        self.assertIsNone(
            result["grounding_report"]
        )


# ==========================================================
# SECTION 1: VALID RELEASE DECISIONS
# ==========================================================


class TestValidDecisions(ReleaseGuardTestCase):

    def test_valid_acceptance(self):

        generation = create_generation()

        verification = create_accepted_result(
            generation
        )

        result = enforce_release_policy(
            generation,
            verification
        )

        self.assertEqual(
            result,
            verification
        )

        self.assertEqual(
            result["final_answer"],
            generation["answer"]
        )


    def test_valid_abstention(self):

        generation, verification = (
            create_abstained_result()
        )

        result = enforce_release_policy(
            generation,
            verification
        )

        self.assertEqual(
            result,
            verification
        )


    def test_valid_rejection(self):

        generation, verification = (
            create_rejected_result()
        )

        result = enforce_release_policy(
            generation,
            verification
        )

        self.assertEqual(
            result,
            verification
        )


    def test_valid_failed_execution(self):

        generation = create_generation()

        with patch(
            LLM_TARGET,
            side_effect=RuntimeError(
                "Simulated provider failure"
            )
        ):

            with self.assertLogs(
                "app.generation.verification_service",
                level="ERROR"
            ):

                verification = (
                    verify_generated_answer(
                        generation
                    )
                )

        result = enforce_release_policy(
            generation,
            verification
        )

        self.assertEqual(
            result,
            verification
        )

        self.assertEqual(
            result["execution_status"],
            "failed"
        )


    def test_inputs_not_mutated(self):

        generation = create_generation()

        verification = create_accepted_result(
            generation
        )

        original_generation = deepcopy(
            generation
        )

        original_verification = deepcopy(
            verification
        )

        enforce_release_policy(
            generation,
            verification
        )

        self.assertEqual(
            generation,
            original_generation
        )

        self.assertEqual(
            verification,
            original_verification
        )


# ==========================================================
# SECTION 2: INVALID ACCEPTANCE RESULTS
# ==========================================================


class TestInvalidAcceptance(ReleaseGuardTestCase):

    def setUp(self):

        self.generation = create_generation()

        self.verification = (
            create_accepted_result(
                self.generation
            )
        )


def make_invalid_acceptance_test(
    field,
    invalid_value
):

    def test(self):

        verification = deepcopy(
            self.verification
        )

        verification[field] = invalid_value

        result = enforce_release_policy(
            self.generation,
            verification
        )

        self.assert_guard_failure(result)

    return test


INVALID_ACCEPTANCE_CASES = [
    (
        "failed_execution",
        "execution_status",
        "failed"
    ),
    (
        "unknown_execution",
        "execution_status",
        "unknown"
    ),
    (
        "unknown_decision",
        "decision",
        "unknown"
    ),
    (
        "release_flag_false",
        "answer_release_allowed",
        False
    ),
    (
        "release_flag_integer",
        "answer_release_allowed",
        1
    ),
    (
        "verification_flag_false",
        "verification_passed",
        False
    ),
    (
        "verification_flag_integer",
        "verification_passed",
        1
    ),
    (
        "incorrect_abstention_flag",
        "is_abstention",
        True
    ),
    (
        "grounding_not_attempted",
        "grounding_attempted",
        False
    ),
    (
        "grounding_not_completed",
        "grounding_completed",
        False
    ),
    (
        "partial_grounding_coverage",
        "grounding_coverage",
        0.9
    ),
    (
        "missing_grounding_coverage",
        "grounding_coverage",
        None
    ),
    (
        "modified_answer",
        "final_answer",
        "Modified factual answer [S1]."
    ),
    (
        "empty_answer",
        "final_answer",
        ""
    ),
    (
        "invalid_answer_type",
        "final_answer",
        123
    ),
    (
        "unexpected_failure_code",
        "failure_code",
        "unexpected_failure"
    ),
    (
        "missing_grounding_report",
        "grounding_report",
        None
    ),
    (
        "invalid_grounding_report",
        "grounding_report",
        []
    )
]


for name, field, value in INVALID_ACCEPTANCE_CASES:

    setattr(
        TestInvalidAcceptance,
        f"test_{name}",
        make_invalid_acceptance_test(
            field,
            value
        )
    )


# ==========================================================
# SECTION 3: INVALID GROUNDING REPORTS
# ==========================================================


class TestInvalidGroundingReports(
    ReleaseGuardTestCase
):

    def setUp(self):

        self.generation = create_generation()

        self.verification = (
            create_accepted_result(
                self.generation
            )
        )


def make_invalid_report_test(
    field,
    invalid_value
):

    def test(self):

        verification = deepcopy(
            self.verification
        )

        verification[
            "grounding_report"
        ][field] = invalid_value

        result = enforce_release_policy(
            self.generation,
            verification
        )

        self.assert_guard_failure(result)

    return test


INVALID_REPORT_CASES = [
    (
        "incomplete_verification",
        "verification_status",
        "incomplete"
    ),
    (
        "failed_response_validation",
        "response_validation_passed",
        False
    ),
    (
        "integer_response_validation",
        "response_validation_passed",
        1
    ),
    (
        "unsupported_claims",
        "all_applicable_claims_supported",
        False
    ),
    (
        "integer_supported_flag",
        "all_applicable_claims_supported",
        1
    )
]


for name, field, value in INVALID_REPORT_CASES:

    setattr(
        TestInvalidGroundingReports,
        f"test_{name}",
        make_invalid_report_test(
            field,
            value
        )
    )


# ==========================================================
# SECTION 4: GENERATION CONSISTENCY
# ==========================================================


class TestGenerationConsistency(
    ReleaseGuardTestCase
):

    def setUp(self):

        self.generation = create_generation()

        self.verification = (
            create_accepted_result(
                self.generation
            )
        )


    def test_incomplete_generation(self):

        self.generation["status"] = "incomplete"

        result = enforce_release_policy(
            self.generation,
            self.verification
        )

        self.assert_guard_failure(result)


    def test_unsuccessful_finish(self):

        self.generation["finish_reason"] = (
            "length"
        )

        result = enforce_release_policy(
            self.generation,
            self.verification
        )

        self.assert_guard_failure(result)


    def test_changed_generation_answer(self):

        self.generation["answer"] = (
            "Changed answer [S1]."
        )

        result = enforce_release_policy(
            self.generation,
            self.verification
        )

        self.assert_guard_failure(result)


    def test_fabricated_citation(self):

        answer = "Example claim [S99]."

        self.generation["answer"] = answer

        self.verification["final_answer"] = (
            answer
        )

        result = enforce_release_policy(
            self.generation,
            self.verification
        )

        self.assert_guard_failure(result)


    def test_missing_citations(self):

        answer = "Example claim without citations."

        self.generation["answer"] = answer

        self.verification["final_answer"] = (
            answer
        )

        result = enforce_release_policy(
            self.generation,
            self.verification
        )

        self.assert_guard_failure(result)


    def test_missing_available_sources(self):

        self.generation["sources"] = []

        result = enforce_release_policy(
            self.generation,
            self.verification
        )

        self.assert_guard_failure(result)


# ==========================================================
# SECTION 5: INVALID ABSTENTION AND REJECTION
# ==========================================================


class TestInvalidFallbackDecisions(
    ReleaseGuardTestCase
):

    def test_abstention_with_factual_answer(self):

        generation, verification = (
            create_abstained_result()
        )

        verification["final_answer"] = (
            SUPPORTED_ANSWER
        )

        result = enforce_release_policy(
            generation,
            verification
        )

        self.assert_guard_failure(result)


    def test_abstention_with_release_permission(self):

        generation, verification = (
            create_abstained_result()
        )

        verification[
            "answer_release_allowed"
        ] = True

        result = enforce_release_policy(
            generation,
            verification
        )

        self.assert_guard_failure(result)


    def test_abstention_with_wrong_generation_status(
        self
    ):

        generation, verification = (
            create_abstained_result()
        )

        generation["status"] = "generated"

        result = enforce_release_policy(
            generation,
            verification
        )

        self.assert_guard_failure(result)


    def test_rejection_with_original_answer(self):

        generation, verification = (
            create_rejected_result()
        )

        verification["final_answer"] = (
            generation["answer"]
        )

        result = enforce_release_policy(
            generation,
            verification
        )

        self.assert_guard_failure(result)


    def test_rejection_with_release_permission(self):

        generation, verification = (
            create_rejected_result()
        )

        verification[
            "answer_release_allowed"
        ] = True

        result = enforce_release_policy(
            generation,
            verification
        )

        self.assert_guard_failure(result)


    def test_rejection_marked_verified(self):

        generation, verification = (
            create_rejected_result()
        )

        verification[
            "verification_passed"
        ] = True

        result = enforce_release_policy(
            generation,
            verification
        )

        self.assert_guard_failure(result)


    def test_missing_verification_result(self):

        result = enforce_release_policy(
            create_generation(),
            None
        )

        self.assert_guard_failure(result)


    def test_empty_verification_result(self):

        result = enforce_release_policy(
            create_generation(),
            {}
        )

        self.assert_guard_failure(result)


# ==========================================================
# SECTION 6: TOKEN ARITHMETIC
# ==========================================================


class TestTokenArithmetic(unittest.TestCase):

    def setUp(self):

        self.generation = create_generation()

        self.generation["usage"] = deepcopy(
            GENERATION_USAGE
        )

        self.verification = (
            create_accepted_result()
        )


    def assert_unknown_usage(self, result):

        self.assertEqual(
            result,
            {
                "prompt_tokens": None,
                "completion_tokens": None,
                "total_tokens": None,
                "usage_complete": False
            }
        )


    def test_valid_combined_usage(self):

        result = calculate_total_usage(
            self.generation,
            self.verification
        )

        self.assertEqual(
            result,
            {
                "prompt_tokens": 1500,
                "completion_tokens": 400,
                "total_tokens": 1900,
                "usage_complete": True
            }
        )


    def test_generation_total_too_low(self):

        self.generation["usage"][
            "total_tokens"
        ] = 500

        result = calculate_total_usage(
            self.generation,
            self.verification
        )

        self.assert_unknown_usage(result)


    def test_generation_total_too_high(self):

        self.generation["usage"][
            "total_tokens"
        ] = 9999

        result = calculate_total_usage(
            self.generation,
            self.verification
        )

        self.assert_unknown_usage(result)


    def test_grounding_total_too_low(self):

        self.verification[
            "grounding_report"
        ]["usage"]["total_tokens"] = 100

        result = calculate_total_usage(
            self.generation,
            self.verification
        )

        self.assert_unknown_usage(result)


    def test_grounding_total_too_high(self):

        self.verification[
            "grounding_report"
        ]["usage"]["total_tokens"] = 9999

        result = calculate_total_usage(
            self.generation,
            self.verification
        )

        self.assert_unknown_usage(result)


    def test_offsetting_arithmetic_errors(self):

        # Combined totals appear correct, but
        # individual provider totals are invalid.

        self.generation["usage"][
            "total_tokens"
        ] = 1100

        self.verification[
            "grounding_report"
        ]["usage"]["total_tokens"] = 800

        result = calculate_total_usage(
            self.generation,
            self.verification
        )

        self.assert_unknown_usage(result)


class TestStrictPolicyRevalidation(ReleaseGuardTestCase):

    def test_boolean_release_guard_coverage(self):

        generation = create_generation()

        verification = create_accepted_result(
            generation
        )

        verification["grounding_coverage"] = True

        result = enforce_release_policy(
            generation_result=generation,
            verification_result=verification
        )

        self.assert_guard_failure(result)


    def test_inconsistent_grounding_report(self):

        generation = create_generation()

        verification = create_accepted_result(
            generation
        )

        verification["grounding_report"][
            "supported_claim_count"
        ] = 99

        self.assertIs(
            verification["verification_passed"],
            True
        )

        self.assertIs(
            verification["answer_release_allowed"],
            True
        )

        self.assertIs(
            verification["grounding_report"][
                "all_applicable_claims_supported"
            ],
            True
        )

        result = enforce_release_policy(
            generation_result=generation,
            verification_result=verification
        )

        self.assert_guard_failure(result)


    def test_invalid_original_abstention(self):

        generation, verification = (
            create_abstained_result()
        )

        generation["answer"] = SUPPORTED_ANSWER

        result = enforce_release_policy(
            generation_result=generation,
            verification_result=verification
        )

        self.assert_guard_failure(result)


    def test_mixed_abstention_marked_accepted(self):

        generation = create_generation()

        verification = create_accepted_result(
            generation
        )

        modified_answer = (
            generation["answer"]
            + "\n\n"
            + CANONICAL_ABSTENTION
        )

        generation["answer"] = modified_answer

        verification["final_answer"] = (
            modified_answer
        )

        result = enforce_release_policy(
            generation_result=generation,
            verification_result=verification
        )

        self.assert_guard_failure(result)


# ==========================================================
# SECTION 7: PIPELINE RELEASE BOUNDARY
# ==========================================================


class TestPipelineReleaseBoundary(
    ReleaseGuardTestCase
):

    def execute_with_verification(
        self,
        verification_callback
    ):

        with patch(
            "app.rag.pipeline.hybrid_search",
            return_value=deepcopy(
                RETRIEVED_CHUNKS
            )
        ):

            with patch(
                "app.generation.answer_generator."
                "generate_llm_response",
                return_value=(
                    create_generation_response()
                )
            ):

                with patch(
                    "app.rag.pipeline."
                    "verify_generated_answer",
                    side_effect=verification_callback
                ):

                    return run_rag_pipeline(
                        db=MagicMock(),
                        question=QUESTION
                    )


    def assert_pipeline_guard_failure(
        self,
        result
    ):

        self.assertEqual(
            result["status"],
            "verification_failed"
        )

        self.assertEqual(
            result["answer"],
            VERIFICATION_FAILURE_RESPONSE
        )

        self.assertEqual(
            result["sources"],
            []
        )

        self.assertEqual(
            result["source_count"],
            0
        )

        self.assertEqual(
            result["verification"][
                "failure_code"
            ],
            "inconsistent_verification_result"
        )


    def test_inconsistent_release_flag(self):

        def verify(**kwargs):

            result = create_accepted_result(
                kwargs["generation_result"]
            )

            result[
                "answer_release_allowed"
            ] = False

            return result

        result = self.execute_with_verification(
            verify
        )

        self.assert_pipeline_guard_failure(
            result
        )


    def test_rejected_answer_not_leaked(self):

        marker = "UNVERIFIED_ANSWER_MARKER"

        def verify(**kwargs):

            _, result = create_rejected_result()

            result["final_answer"] = marker

            return result

        result = self.execute_with_verification(
            verify
        )

        self.assert_pipeline_guard_failure(
            result
        )

        self.assertNotIn(
            marker,
            json.dumps(result)
        )


    def test_verification_answer_mutation(self):

        def verify(**kwargs):

            generation = kwargs[
                "generation_result"
            ]

            result = create_accepted_result(
                generation
            )

            generation["answer"] = (
                "Modified answer [S1]."
            )

            result["final_answer"] = (
                generation["answer"]
            )

            return result

        result = self.execute_with_verification(
            verify
        )

        self.assert_pipeline_guard_failure(
            result
        )


    def test_source_snapshot_isolation(self):

        marker = "MUTATED_SOURCE_MARKER"

        def verify(**kwargs):

            generation = kwargs[
                "generation_result"
            ]

            result = create_accepted_result(
                generation
            )

            generation["sources"][0][
                "content"
            ] = marker

            return result

        result = self.execute_with_verification(
            verify
        )

        self.assertEqual(
            result["status"],
            "verified"
        )

        self.assertEqual(
            result["source_count"],
            1
        )

        self.assertEqual(
            result["sources"][0]["content"],
            RETRIEVED_CHUNKS[0]["content"]
        )

        self.assertNotIn(
            marker,
            json.dumps(result)
        )


    def test_missing_service_result(self):

        result = self.execute_with_verification(
            lambda **kwargs: None
        )

        self.assert_pipeline_guard_failure(
            result
        )


# ==========================================================
# TEST EXECUTION
# ==========================================================


if __name__ == "__main__":

    print("=" * 75)

    print(
        "PIPELINE RELEASE GUARD "
        "REGRESSION TESTS"
    )

    print("=" * 75)

    loader = unittest.TestLoader()

    suite = loader.loadTestsFromModule(
        __import__(__name__)
    )

    total_tests = suite.countTestCases()

    print("Total test cases:", total_tests)

    with patch(
        "app.generation.llm_client.get_groq_client",
        side_effect=AssertionError(
            "Unexpected external API request."
        )
    ) as external_client:

        result = unittest.TextTestRunner(
            verbosity=2
        ).run(suite)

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
            "All pipeline release guard "
            "regression tests passed."
        )

    print("=" * 75)

    if not result.wasSuccessful():

        raise SystemExit(1)
