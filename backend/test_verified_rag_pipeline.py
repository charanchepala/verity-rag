
import json
import unittest

from copy import deepcopy
from unittest.mock import patch, MagicMock

from app.rag.pipeline import (
    run_rag_pipeline,
    resolve_pipeline_status,
    select_released_sources,
    calculate_total_usage,
    build_verification_summary
)

from app.generation.constants import (
    CANONICAL_ABSTENTION
)

from app.generation.verification_decision import (
    VERIFICATION_FAILURE_RESPONSE
)

from test_verification_decision import (
    create_generation,
    SUPPORTED_ANSWER
)

from test_verification_service import (
    create_assessment,
    create_llm_response,
    create_rate_limit_error
)


RETRIEVAL_TARGET = (
    "app.rag.pipeline.hybrid_search"
)

GENERATION_LLM_TARGET = (
    "app.generation.answer_generator."
    "generate_llm_response"
)

GROUNDING_LLM_TARGET = (
    "app.generation.grounding_verifier."
    "generate_llm_response"
)

LOGGER_NAME = (
    "app.generation.verification_service"
)


# ==========================================================
# TEST FIXTURES
# ==========================================================


QUESTION = "What is multifactor authentication?"

DOCUMENT_ID = "document-001"


RETRIEVED_CHUNKS = [
    {
        "document_id": DOCUMENT_ID,
        "chunk_id": "chunk-001",
        "chunk_index": 0,
        "page_number": 1,
        "content": (
            "Multifactor authentication combines two "
            "or more independent authentication factors."
        ),
        "rrf_score": 0.0328
    },
    {
        "document_id": DOCUMENT_ID,
        "chunk_id": "chunk-002",
        "chunk_index": 1,
        "page_number": 2,
        "content": (
            "Password reuse increases security risks."
        ),
        "rrf_score": 0.0317
    },
    {
        "document_id": DOCUMENT_ID,
        "chunk_id": "chunk-003",
        "chunk_index": 2,
        "page_number": 3,
        "content": (
            "Password reset tokens expire "
            "after exactly 15 minutes."
        ),
        "rrf_score": 0.0161
    }
]


GENERATION_USAGE = {
    "prompt_tokens": 1000,
    "completion_tokens": 200,
    "total_tokens": 1200
}


def create_generation_response(
    answer=SUPPORTED_ANSWER,
    finish_reason="stop",
    usage=None
):

    return {
        "answer": answer,
        "provider": "groq",
        "model": "openai/gpt-oss-120b",
        "finish_reason": finish_reason,
        "usage": (
            deepcopy(GENERATION_USAGE)
            if usage is None
            else usage
        )
    }


def create_verification_fixture(
    decision="accepted",
    execution_status="completed",
    grounding_attempted=True,
    grounding_report=None
):

    return {
        "decision": decision,
        "execution_status": execution_status,
        "verification_passed": (
            decision == "accepted"
        ),
        "answer_release_allowed": (
            decision == "accepted"
        ),
        "is_abstention": (
            decision == "abstained"
        ),
        "final_answer": SUPPORTED_ANSWER,
        "reasons": [],
        "blocked_claims": [],
        "grounding_coverage": 1.0,
        "grounding_attempted": grounding_attempted,
        "grounding_completed": (
            grounding_report is not None
        ),
        "grounding_report": grounding_report,
        "failure_code": None,
        "failure_stage": None,
        "latency_seconds": 0.1
    }


# ==========================================================
# SHARED PIPELINE TEST CASE
# ==========================================================


class PipelineTestCase(unittest.TestCase):

    def execute_pipeline(
        self,
        answer=SUPPORTED_ANSWER,
        assessments=None,
        chunks=None,
        finish_reason="stop",
        generation_usage=None,
        grounding_error=None,
        question=QUESTION,
        top_k=3
    ):

        selected_chunks = (
            deepcopy(RETRIEVED_CHUNKS)
            if chunks is None
            else deepcopy(chunks)
        )

        generation_response = (
            create_generation_response(
                answer=answer,
                finish_reason=finish_reason,
                usage=generation_usage
            )
        )

        grounding_response = create_llm_response(
            assessments
        )

        with patch(
            RETRIEVAL_TARGET,
            return_value=selected_chunks
        ) as retrieval_mock:

            with patch(
                GENERATION_LLM_TARGET,
                return_value=generation_response
            ) as generation_mock:

                with patch(
                    GROUNDING_LLM_TARGET,
                    return_value=grounding_response,
                    side_effect=grounding_error
                ) as grounding_mock:

                    result = run_rag_pipeline(
                        db=MagicMock(),
                        question=question,
                        document_id=DOCUMENT_ID,
                        top_k=top_k
                    )

                    calls = {
                        "retrieval": (
                            retrieval_mock.call_count
                        ),
                        "generation": (
                            generation_mock.call_count
                        ),
                        "grounding": (
                            grounding_mock.call_count
                        )
                    }

        return result, calls


    def assert_blocked_answer(
        self,
        result,
        expected_status
    ):

        self.assertEqual(
            result["status"],
            expected_status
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

        self.assertFalse(
            result["verification"][
                "answer_release_allowed"
            ]
        )

        self.assertFalse(
            result["verification"][
                "verification_passed"
            ]
        )


# ==========================================================
# SECTION 1: SUCCESSFUL VERIFIED ANSWERS
# ==========================================================


class TestVerifiedAnswers(PipelineTestCase):

    def test_supported_answer(self):

        result, calls = self.execute_pipeline()

        self.assertEqual(
            result["status"],
            "verified"
        )

        self.assertEqual(
            result["generation_status"],
            "generated"
        )

        self.assertEqual(
            result["answer"],
            SUPPORTED_ANSWER
        )

        self.assertTrue(
            result["verification"][
                "verification_passed"
            ]
        )

        self.assertEqual(
            calls,
            {
                "retrieval": 1,
                "generation": 1,
                "grounding": 1
            }
        )



    def test_complete_supporting_citation_coverage(self):

        chunks = deepcopy(RETRIEVED_CHUNKS)

        chunks[1]["content"] = (
            "Multifactor authentication requires "
            "multiple independent authentication factors."
        )

        answer = (
            "MFA combines independent "
            "authentication factors [S1][S2]."
        )

        assessment = create_assessment("C1")

        assessment["supporting_source_ids"] = [
            "S1",
            "S2"
        ]

        result, calls = self.execute_pipeline(
            answer=answer,
            assessments=[assessment],
            chunks=chunks
        )

        self.assertEqual(
            result["status"],
            "verified"
        )

        self.assertEqual(
            result["answer"],
            answer
        )

        self.assertEqual(
            result["source_count"],
            2
        )

        self.assertEqual(
            {
                source["source_id"]
                for source in result["sources"]
            },
            {"S1", "S2"}
        )

        verification = result["verification"]

        self.assertIs(
            verification["verification_passed"],
            True
        )

        self.assertIs(
            verification["answer_release_allowed"],
            True
        )

        self.assertEqual(
            verification["grounding_coverage"],
            1.0
        )

        self.assertEqual(
            calls,
            {
                "retrieval": 1,
                "generation": 1,
                "grounding": 1
            }
        )



    def test_only_cited_sources_released(self):

        result, _ = self.execute_pipeline()

        self.assertEqual(
            result["source_count"],
            1
        )

        self.assertEqual(
            result["sources"][0]["source_id"],
            "S1"
        )

        self.assertEqual(
            result["retrieval"][
                "retrieved_chunk_count"
            ],
            3
        )


    def test_multiple_supported_claims(self):

        answer = (
            SUPPORTED_ANSWER
            + "\nPassword reuse increases "
            "security risks [S2]."
        )

        result, calls = self.execute_pipeline(
            answer=answer,
            assessments=[
                create_assessment("C1"),
                create_assessment(
                    "C2",
                    source_id="S2"
                )
            ]
        )

        self.assertEqual(
            result["status"],
            "verified"
        )

        self.assertEqual(
            result["source_count"],
            2
        )

        self.assertEqual(
            calls["grounding"],
            1
        )


    def test_duplicate_citations_do_not_duplicate_sources(self):

        result, _ = self.execute_pipeline(
            answer=(
                "MFA combines independent "
                "authentication factors [S1][S1]."
            )
        )

        self.assertEqual(
            result["status"],
            "verified"
        )

        self.assertEqual(
            result["source_count"],
            1
        )





    def test_citation_normalization(self):

        result, _ = self.execute_pipeline(
            answer=(
                "MFA combines independent "
                "authentication factors 【S1】."
            )
        )

        self.assertEqual(
            result["status"],
            "verified"
        )

        self.assertIn(
            "[S1]",
            result["answer"]
        )


    def test_question_whitespace_normalization(self):

        result, _ = self.execute_pipeline(
            question="  " + QUESTION + "  "
        )

        self.assertEqual(
            result["question"],
            QUESTION
        )


    def test_retrieval_metadata(self):

        result, _ = self.execute_pipeline(
            top_k=5
        )

        self.assertEqual(
            result["retrieval"],
            {
                "method": "hybrid",
                "requested_top_k": 5,
                "retrieved_chunk_count": 3,
                "document_id": DOCUMENT_ID
            }
        )


    def test_generation_metadata_preserved(self):

        result, _ = self.execute_pipeline()

        self.assertEqual(
            result["provider"],
            "groq"
        )

        self.assertEqual(
            result["model"],
            "openai/gpt-oss-120b"
        )

        self.assertEqual(
            result["finish_reason"],
            "stop"
        )

        self.assertEqual(
            result["usage"],
            GENERATION_USAGE
        )


    def test_json_serializable_response(self):

        result, _ = self.execute_pipeline()

        self.assertEqual(
            json.loads(json.dumps(result)),
            result
        )


# ==========================================================
# SECTION 2: CONTROLLED REJECTIONS
# ==========================================================


class TestRejectedAnswers(PipelineTestCase):

    def test_unsupported_claim(self):

        result, _ = self.execute_pipeline(
            answer="MFA prevents every attack [S1].",
            assessments=[
                create_assessment(
                    status="unsupported"
                )
            ]
        )

        self.assert_blocked_answer(
            result,
            "verification_rejected"
        )



    def test_incomplete_supporting_citation_coverage(self):

        answer = (
            "MFA combines independent "
            "authentication factors [S1][S2]."
        )

        assessment = create_assessment("C1")

        assessment["supporting_source_ids"] = [
            "S1"
        ]

        result, calls = self.execute_pipeline(
            answer=answer,
            assessments=[assessment]
        )

        self.assert_blocked_answer(
            result,
            "verification_rejected"
        )

        verification = result["verification"]

        self.assertEqual(
            verification["execution_status"],
            "completed"
        )

        self.assertIn(
            "unsupported_additional_citations",
            verification["reasons"]
        )

        self.assertEqual(
            verification["grounding_coverage"],
            1.0
        )

        self.assertEqual(
            verification["blocked_claim_count"],
            1
        )

        self.assertIs(
            verification["grounding_attempted"],
            True
        )

        self.assertIs(
            verification["grounding_completed"],
            True
        )

        self.assertEqual(
            calls,
            {
                "retrieval": 1,
                "generation": 1,
                "grounding": 1
            }
        )



    def test_mixed_abstention_response_rejected(self):

        answer = (
            SUPPORTED_ANSWER
            + "\n\n"
            + CANONICAL_ABSTENTION
        )

        result, calls = self.execute_pipeline(
            answer=answer
        )

        self.assert_blocked_answer(
            result,
            "verification_rejected"
        )

        verification = result["verification"]

        self.assertEqual(
            result["generation_status"],
            "generated"
        )

        self.assertEqual(
            verification["execution_status"],
            "completed"
        )

        self.assertEqual(
            verification["decision"],
            "rejected"
        )

        self.assertEqual(
            verification["reasons"],
            ["mixed_abstention_response"]
        )

        self.assertIs(
            verification["grounding_attempted"],
            False
        )

        self.assertIs(
            verification["grounding_completed"],
            False
        )

        self.assertIsNone(
            verification["grounding_coverage"]
        )

        self.assertIsNone(
            verification["verification_method"]
        )

        self.assertEqual(
            verification["blocked_claim_count"],
            0
        )

        self.assertEqual(
            calls,
            {
                "retrieval": 1,
                "generation": 1,
                "grounding": 0
            }
        )



    def test_partially_supported_claim(self):

        result, _ = self.execute_pipeline(
            assessments=[
                create_assessment(
                    status="partially_supported"
                )
            ]
        )

        self.assert_blocked_answer(
            result,
            "verification_rejected"
        )


    def test_contradicted_claim(self):

        result, _ = self.execute_pipeline(
            assessments=[
                create_assessment(
                    status="contradicted"
                )
            ]
        )

        self.assert_blocked_answer(
            result,
            "verification_rejected"
        )


    def test_unverifiable_claim(self):

        result, _ = self.execute_pipeline(
            assessments=[
                create_assessment(
                    status="unverifiable"
                )
            ]
        )

        self.assert_blocked_answer(
            result,
            "verification_rejected"
        )


    def test_semantic_exemption(self):

        result, _ = self.execute_pipeline(
            assessments=[
                create_assessment(
                    status="not_applicable"
                )
            ]
        )

        self.assert_blocked_answer(
            result,
            "verification_rejected"
        )


    def test_fabricated_citation(self):

        result, calls = self.execute_pipeline(
            answer="MFA combines factors [S99]."
        )

        self.assert_blocked_answer(
            result,
            "verification_rejected"
        )

        self.assertEqual(
            calls["grounding"],
            0
        )


    def test_missing_citations(self):

        result, calls = self.execute_pipeline(
            answer="MFA combines independent factors."
        )

        self.assert_blocked_answer(
            result,
            "verification_rejected"
        )

        self.assertEqual(
            calls["grounding"],
            0
        )


    def test_malformed_citation(self):

        result, calls = self.execute_pipeline(
            answer="MFA combines factors [S1][Sx]."
        )

        self.assert_blocked_answer(
            result,
            "verification_rejected"
        )

        self.assertEqual(
            calls["grounding"],
            0
        )


    def test_incomplete_generation(self):

        result, calls = self.execute_pipeline(
            finish_reason="length"
        )

        self.assert_blocked_answer(
            result,
            "verification_rejected"
        )

        self.assertEqual(
            result["generation_status"],
            "incomplete"
        )

        self.assertEqual(
            calls["grounding"],
            0
        )


    def test_unsupported_additional_claim(self):

        result, _ = self.execute_pipeline(
            answer=(
                SUPPORTED_ANSWER
                + "\nMFA prevents every attack."
            ),
            assessments=[
                create_assessment("C1"),
                create_assessment(
                    "C2",
                    status="unsupported"
                )
            ]
        )

        self.assert_blocked_answer(
            result,
            "verification_rejected"
        )

        self.assertEqual(
            result["verification"][
                "grounding_coverage"
            ],
            0.5
        )


# ==========================================================
# SECTION 3: ABSTENTION AND EMPTY RETRIEVAL
# ==========================================================


class TestPipelineAbstention(PipelineTestCase):

    def test_empty_retrieval(self):

        result, calls = self.execute_pipeline(
            chunks=[]
        )

        self.assertEqual(
            result["status"],
            "insufficient_context"
        )

        self.assertEqual(
            result["answer"],
            CANONICAL_ABSTENTION
        )

        self.assertEqual(
            calls,
            {
                "retrieval": 1,
                "generation": 0,
                "grounding": 0
            }
        )

        self.assertEqual(
            result["sources"],
            []
        )


    def test_llm_generated_abstention(self):

        result, calls = self.execute_pipeline(
            answer=CANONICAL_ABSTENTION
        )

        self.assertEqual(
            result["status"],
            "insufficient_context"
        )

        self.assertEqual(
            result["source_count"],
            0
        )

        self.assertEqual(
            calls["generation"],
            1
        )

        self.assertEqual(
            calls["grounding"],
            0
        )


    def test_abstention_preserves_retrieval_count(self):

        result, _ = self.execute_pipeline(
            answer=CANONICAL_ABSTENTION
        )

        self.assertEqual(
            result["retrieval"][
                "retrieved_chunk_count"
            ],
            3
        )

        self.assertEqual(
            result["source_count"],
            0
        )


    def test_abstention_not_verified(self):

        result, _ = self.execute_pipeline(
            answer=CANONICAL_ABSTENTION
        )

        self.assertFalse(
            result["verification"][
                "verification_passed"
            ]
        )

        self.assertTrue(
            result["verification"][
                "is_abstention"
            ]
        )


# ==========================================================
# SECTION 4: VERIFICATION FAILURES
# ==========================================================


class TestPipelineFailures(PipelineTestCase):

    def test_provider_rate_limit(self):

        with self.assertLogs(
            LOGGER_NAME,
            level="ERROR"
        ):

            result, calls = self.execute_pipeline(
                grounding_error=(
                    create_rate_limit_error()
                )
            )

        self.assert_blocked_answer(
            result,
            "verification_failed"
        )

        self.assertEqual(
            result["verification"][
                "failure_code"
            ],
            "verification_provider_rate_limit"
        )

        self.assertEqual(
            calls["grounding"],
            1
        )


    def test_unexpected_grounding_failure(self):

        with self.assertLogs(
            LOGGER_NAME,
            level="ERROR"
        ):

            result, _ = self.execute_pipeline(
                grounding_error=RuntimeError(
                    "Simulated internal failure"
                )
            )

        self.assert_blocked_answer(
            result,
            "verification_failed"
        )


    def test_invalid_grounding_json(self):

        with patch(
            RETRIEVAL_TARGET,
            return_value=RETRIEVED_CHUNKS
        ):

            with patch(
                GENERATION_LLM_TARGET,
                return_value=(
                    create_generation_response()
                )
            ):

                response = create_llm_response()

                response["answer"] = "{invalid JSON}"

                with patch(
                    GROUNDING_LLM_TARGET,
                    return_value=response
                ):

                    with self.assertLogs(
                        LOGGER_NAME,
                        level="ERROR"
                    ):

                        result = run_rag_pipeline(
                            db=MagicMock(),
                            question=QUESTION
                        )

        self.assert_blocked_answer(
            result,
            "verification_failed"
        )

        self.assertEqual(
            result["verification"][
                "failure_code"
            ],
            "invalid_grounding_response"
        )


    def test_failure_does_not_expose_exception(self):

        marker = "SYNTHETIC_PRIVATE_ERROR_MARKER"

        with self.assertLogs(
            LOGGER_NAME,
            level="ERROR"
        ):

            result, _ = self.execute_pipeline(
                grounding_error=RuntimeError(marker)
            )

        self.assertNotIn(
            marker,
            json.dumps(result)
        )


    def test_failed_verification_usage_unknown(self):

        with self.assertLogs(
            LOGGER_NAME,
            level="ERROR"
        ):

            result, _ = self.execute_pipeline(
                grounding_error=RuntimeError(
                    "Simulated failure"
                )
            )

        self.assertEqual(
            result["total_usage"],
            {
                "prompt_tokens": None,
                "completion_tokens": None,
                "total_tokens": None,
                "usage_complete": False
            }
        )


# ==========================================================
# SECTION 5: TOKEN ACCOUNTING
# ==========================================================


class TestTokenAccounting(PipelineTestCase):

    def test_combined_usage(self):

        result, _ = self.execute_pipeline()

        self.assertEqual(
            result["total_usage"],
            {
                "prompt_tokens": 1500,
                "completion_tokens": 400,
                "total_tokens": 1900,
                "usage_complete": True
            }
        )



    def test_mixed_abstention_generation_only_usage(self):

        answer = (
            SUPPORTED_ANSWER
            + "\n\n"
            + CANONICAL_ABSTENTION
        )

        result, calls = self.execute_pipeline(
            answer=answer
        )

        self.assert_blocked_answer(
            result,
            "verification_rejected"
        )

        self.assertEqual(
            result["total_usage"],
            {
                "prompt_tokens": 1000,
                "completion_tokens": 200,
                "total_tokens": 1200,
                "usage_complete": True
            }
        )

        self.assertEqual(
            result["verification"][
                "llm_request_count"
            ],
            0
        )

        self.assertEqual(
            calls["generation"],
            1
        )

        self.assertEqual(
            calls["grounding"],
            0
        )



    def test_abstention_generation_only_usage(self):

        result, _ = self.execute_pipeline(
            answer=CANONICAL_ABSTENTION
        )

        self.assertEqual(
            result["total_usage"],
            {
                **GENERATION_USAGE,
                "usage_complete": True
            }
        )


    def test_empty_retrieval_zero_usage(self):

        result, _ = self.execute_pipeline(
            chunks=[]
        )

        self.assertEqual(
            result["total_usage"],
            {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
                "usage_complete": True
            }
        )


    def test_preliminary_rejection_usage(self):

        result, _ = self.execute_pipeline(
            answer="Invalid citation [S99]."
        )

        self.assertEqual(
            result["total_usage"],
            {
                **GENERATION_USAGE,
                "usage_complete": True
            }
        )


    def test_semantic_rejection_includes_usage(self):

        result, _ = self.execute_pipeline(
            assessments=[
                create_assessment(
                    status="unsupported"
                )
            ]
        )

        self.assertEqual(
            result["total_usage"]["total_tokens"],
            1900
        )


    def test_missing_generation_usage(self):

        result, _ = self.execute_pipeline(
            generation_usage={}
        )

        self.assertFalse(
            result["total_usage"]["usage_complete"]
        )

        self.assertIsNone(
            result["total_usage"]["total_tokens"]
        )


    def test_negative_generation_usage(self):

        generation = {
            "usage": {
                "prompt_tokens": -1,
                "completion_tokens": 200,
                "total_tokens": 199
            }
        }

        verification = create_verification_fixture(
            grounding_attempted=False
        )

        result = calculate_total_usage(
            generation,
            verification
        )

        self.assertFalse(
            result["usage_complete"]
        )


    def test_boolean_token_usage_rejected(self):

        generation = {
            "usage": {
                "prompt_tokens": True,
                "completion_tokens": 200,
                "total_tokens": 201
            }
        }

        verification = create_verification_fixture(
            grounding_attempted=False
        )

        result = calculate_total_usage(
            generation,
            verification
        )

        self.assertFalse(
            result["usage_complete"]
        )


    def test_incomplete_grounding_usage(self):

        generation = {
            "usage": GENERATION_USAGE
        }

        verification = create_verification_fixture(
            grounding_report={
                "usage_complete": False,
                "usage": None
            }
        )

        result = calculate_total_usage(
            generation,
            verification
        )

        self.assertFalse(
            result["usage_complete"]
        )


# ==========================================================
# SECTION 6: RESPONSE DATA SAFETY
# ==========================================================


class TestResponseDataSafety(PipelineTestCase):

    def test_rejected_claim_text_not_exposed(self):

        marker = "UNVERIFIED_PRIVATE_CLAIM_MARKER"

        result, _ = self.execute_pipeline(
            answer=marker + " [S1].",
            assessments=[
                create_assessment(
                    status="unsupported"
                )
            ]
        )

        self.assertNotIn(
            marker,
            json.dumps(result)
        )


    def test_raw_assessments_not_exposed(self):

        result, _ = self.execute_pipeline()

        self.assertNotIn(
            "assessments",
            result["verification"]
        )

        self.assertNotIn(
            "grounding_report",
            result["verification"]
        )

        self.assertNotIn(
            "blocked_claims",
            result["verification"]
        )


    def test_raw_grounding_reasoning_not_exposed(self):

        marker = "INTERNAL_REASONING_MARKER"

        assessment = create_assessment()

        assessment["reasoning"] = marker

        result, _ = self.execute_pipeline(
            assessments=[assessment]
        )

        self.assertNotIn(
            marker,
            json.dumps(result)
        )


    def test_uncited_source_content_not_exposed(self):

        chunks = deepcopy(RETRIEVED_CHUNKS)

        marker = "UNCITED_PRIVATE_SOURCE_MARKER"

        chunks[2]["content"] = marker

        result, _ = self.execute_pipeline(
            chunks=chunks
        )

        self.assertNotIn(
            marker,
            json.dumps(result)
        )


    def test_rejected_source_content_not_exposed(self):

        chunks = deepcopy(RETRIEVED_CHUNKS)

        marker = "REJECTED_SOURCE_CONTENT_MARKER"

        chunks[0]["content"] = marker

        result, _ = self.execute_pipeline(
            chunks=chunks,
            assessments=[
                create_assessment(
                    status="unsupported"
                )
            ]
        )

        self.assertNotIn(
            marker,
            json.dumps(result)
        )


    def test_blocked_claim_count_preserved(self):

        result, _ = self.execute_pipeline(
            assessments=[
                create_assessment(
                    status="unsupported"
                )
            ]
        )

        self.assertEqual(
            result["verification"][
                "blocked_claim_count"
            ],
            1
        )


    def test_response_field_allowlist(self):

        result, _ = self.execute_pipeline()

        self.assertEqual(
            set(result),
            {
                "question",
                "answer",
                "status",
                "generation_status",
                "sources",
                "source_count",
                "provider",
                "model",
                "finish_reason",
                "usage",
                "total_usage",
                "retrieval",
                "verification",
                "latency"
            }
        )


# ==========================================================
# SECTION 7: LATENCY METADATA
# ==========================================================


class TestLatencyMetadata(PipelineTestCase):

    def test_latency_fields(self):

        result, _ = self.execute_pipeline()

        self.assertEqual(
            set(result["latency"]),
            {
                "retrieval_seconds",
                "generation_seconds",
                "verification_seconds",
                "total_seconds"
            }
        )


    def test_non_negative_latencies(self):

        result, _ = self.execute_pipeline()

        for value in result["latency"].values():

            self.assertGreaterEqual(
                value,
                0
            )


    def test_total_latency_covers_each_stage(self):

        result, _ = self.execute_pipeline()

        latency = result["latency"]

        for key in [
            "retrieval_seconds",
            "generation_seconds",
            "verification_seconds"
        ]:

            self.assertGreaterEqual(
                latency["total_seconds"],
                latency[key]
            )


# ==========================================================
# SECTION 8: PIPELINE INPUT VALIDATION
# ==========================================================


class TestPipelineInputValidation(unittest.TestCase):

    def assert_invalid_input(
        self,
        question,
        top_k,
        expected_exception
    ):

        with patch(
            RETRIEVAL_TARGET
        ) as retrieval_mock:

            with self.assertRaises(
                expected_exception
            ):

                run_rag_pipeline(
                    db=MagicMock(),
                    question=question,
                    top_k=top_k
                )

            retrieval_mock.assert_not_called()


    def test_empty_question(self):

        self.assert_invalid_input(
            "",
            3,
            ValueError
        )


    def test_whitespace_question(self):

        self.assert_invalid_input(
            " \n ",
            3,
            ValueError
        )


    def test_invalid_question_type(self):

        self.assert_invalid_input(
            None,
            3,
            TypeError
        )


    def test_zero_top_k(self):

        self.assert_invalid_input(
            QUESTION,
            0,
            ValueError
        )


    def test_negative_top_k(self):

        self.assert_invalid_input(
            QUESTION,
            -1,
            ValueError
        )


    def test_float_top_k(self):

        self.assert_invalid_input(
            QUESTION,
            2.5,
            TypeError
        )


    def test_boolean_top_k(self):

        self.assert_invalid_input(
            QUESTION,
            True,
            TypeError
        )


# ==========================================================
# SECTION 9: PIPELINE HELPER FUNCTIONS
# ==========================================================


class TestPipelineHelpers(unittest.TestCase):

    def test_accepted_status(self):

        verification = create_verification_fixture()

        self.assertEqual(
            resolve_pipeline_status(verification),
            "verified"
        )


    def test_abstained_status(self):

        verification = create_verification_fixture(
            decision="abstained"
        )

        self.assertEqual(
            resolve_pipeline_status(verification),
            "insufficient_context"
        )


    def test_rejected_status(self):

        verification = create_verification_fixture(
            decision="rejected"
        )

        self.assertEqual(
            resolve_pipeline_status(verification),
            "verification_rejected"
        )


    def test_failed_status(self):

        verification = create_verification_fixture(
            decision="rejected",
            execution_status="failed"
        )

        self.assertEqual(
            resolve_pipeline_status(verification),
            "verification_failed"
        )


    def test_unknown_decision(self):

        verification = create_verification_fixture(
            decision="unknown"
        )

        with self.assertRaises(ValueError):

            resolve_pipeline_status(
                verification
            )


    def test_release_flag_blocks_sources(self):

        verification = create_verification_fixture()

        verification["answer_release_allowed"] = False

        generation = create_generation()

        result = select_released_sources(
            generation["sources"],
            verification
        )

        self.assertEqual(result, [])


    def test_failed_execution_blocks_sources(self):

        verification = create_verification_fixture(
            execution_status="failed"
        )

        generation = create_generation()

        result = select_released_sources(
            generation["sources"],
            verification
        )

        self.assertEqual(result, [])


    def test_skipped_grounding_request_count(self):

        verification = create_verification_fixture(
            decision="abstained",
            grounding_attempted=False
        )

        summary = build_verification_summary(
            verification
        )

        self.assertEqual(
            summary["llm_request_count"],
            0
        )


    def test_failed_grounding_request_count_unknown(self):

        verification = create_verification_fixture(
            decision="rejected",
            execution_status="failed",
            grounding_attempted=True
        )

        summary = build_verification_summary(
            verification
        )

        self.assertIsNone(
            summary["llm_request_count"]
        )


# ==========================================================
# TEST EXECUTION
# ==========================================================


if __name__ == "__main__":

    print("=" * 75)

    print(
        "VERIFIED RAG PIPELINE "
        "INTEGRATION TESTS"
    )

    print("=" * 75)

    loader = unittest.TestLoader()

    suite = unittest.TestSuite()

    test_classes = [
        TestVerifiedAnswers,
        TestRejectedAnswers,
        TestPipelineAbstention,
        TestPipelineFailures,
        TestTokenAccounting,
        TestResponseDataSafety,
        TestLatencyMetadata,
        TestPipelineInputValidation,
        TestPipelineHelpers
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
            "All verified RAG pipeline "
            "integration tests passed."
        )

    print("=" * 75)

    if not result.wasSuccessful():

        raise SystemExit(1)
