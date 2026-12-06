
import json
import unittest

from copy import deepcopy
from unittest.mock import patch

from app.generation.verification_decision import (
    evaluate_verification_decision,
    build_decision,
    VERIFICATION_FAILURE_RESPONSE
)

from app.generation.deterministic_grounding import (
    CANONICAL_ABSTENTION,
    classify_deterministic_claim
)

from app.generation.claim_evidence_mapper import (
    map_claims_to_evidence
)

from app.generation.grounding_response_parser import (
    parse_grounding_response
)

from app.generation.grounding_verifier import (
    calculate_grounding_metrics
)


# ==========================================================
# TEST FIXTURES
# ==========================================================


SOURCES = [
    {
        "source_id": "S1",
        "document_id": "document-001",
        "chunk_id": "chunk-001",
        "chunk_index": 0,
        "page_number": 1,
        "content": (
            "Multifactor authentication combines two "
            "or more independent authentication factors."
        )
    },
    {
        "source_id": "S2",
        "document_id": "document-001",
        "chunk_id": "chunk-002",
        "chunk_index": 1,
        "page_number": 2,
        "content": (
            "Password reuse increases security risks."
        )
    },
    {
        "source_id": "S3",
        "document_id": "document-001",
        "chunk_id": "chunk-003",
        "chunk_index": 2,
        "page_number": 3,
        "content": (
            "Password reset tokens expire "
            "after exactly 15 minutes."
        )
    }
]


SUPPORTED_ANSWER = (
    "MFA combines two or more independent "
    "authentication factors [S1]."
)


def create_generation(
    answer=SUPPORTED_ANSWER,
    status="generated",
    finish_reason="stop",
    sources=None
):

    selected_sources = (
        deepcopy(SOURCES)
        if sources is None
        else deepcopy(sources)
    )

    return {
        "question": "Example question",
        "answer": answer,
        "sources": selected_sources,
        "source_count": len(selected_sources),
        "status": status,
        "finish_reason": finish_reason,
        "provider": "groq",
        "model": "openai/gpt-oss-120b"
    }


def create_grounding_report(
    generation,
    statuses=None
):

    statuses = statuses or {}

    mapping = map_claims_to_evidence(
        answer=generation["answer"],
        sources=generation["sources"]
    )

    claims = mapping["claims"]

    assessments = []

    methods = {}

    for claim in claims:

        claim_id = claim["claim_id"]

        deterministic = (
            classify_deterministic_claim(claim)
        )

        if deterministic is not None:

            assessments.append(deterministic)

            methods[claim_id] = "deterministic"

            continue

        methods[claim_id] = "semantic"

        status = statuses.get(
            claim_id,
            "supported"
        )

        evidence_ids = [
            evidence["source_id"]
            for evidence in claim["evidence"]
        ]

        assessments.append({
            "claim_id": claim_id,
            "grounding_status": status,
            "reasoning": (
                f"Mock assessment for {claim_id}."
            ),
            "supporting_source_ids": (
                evidence_ids[:1]
                if status in {
                    "supported",
                    "partially_supported"
                }
                else []
            ),
            "contradicting_source_ids": (
                evidence_ids[:1]
                if status == "contradicted"
                else []
            )
        })

    validated = parse_grounding_response(
        response_text=json.dumps({
            "assessments": assessments
        }),
        claims=claims
    )

    status_counts = validated["status_counts"]

    metrics = calculate_grounding_metrics(
        status_counts
    )

    semantic_count = sum(
        method == "semantic"
        for method in methods.values()
    )

    deterministic_count = sum(
        method == "deterministic"
        for method in methods.values()
    )

    return {
        "verification_status": "completed",
        "verification_method": (
            "hybrid"
            if semantic_count and deterministic_count
            else "semantic"
            if semantic_count
            else "deterministic"
        ),
        "response_validation_passed": True,
        "semantic_response_validation_passed": (
            True if semantic_count else None
        ),
        "semantic_verification_performed": (
            bool(semantic_count)
        ),
        "deterministic_verification_performed": (
            bool(deterministic_count)
        ),
        "claim_count": len(claims),
        "semantic_claim_count": semantic_count,
        "deterministic_claim_count": (
            deterministic_count
        ),
        "assessment_methods": methods,
        "assessments": validated["assessments"],
        "status_counts": status_counts,
        **metrics
    }


# ==========================================================
# SHARED ASSERTIONS
# ==========================================================


class DecisionTestCase(unittest.TestCase):

    def assert_accepted(
        self,
        generation,
        grounding
    ):

        result = evaluate_verification_decision(
            generation,
            grounding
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

        self.assertFalse(
            result["is_abstention"]
        )

        self.assertEqual(
            result["final_answer"],
            generation["answer"]
        )

        self.assertEqual(
            result["blocked_claims"],
            []
        )

        self.assertEqual(
            result["grounding_coverage"],
            1.0
        )

        return result


    def assert_rejected(
        self,
        generation,
        grounding=None,
        expected_reason=None
    ):

        result = evaluate_verification_decision(
            generation,
            grounding
        )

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

        if expected_reason is not None:

            self.assertIn(
                expected_reason,
                result["reasons"]
            )

        return result


    def assert_abstained(self, generation):

        result = evaluate_verification_decision(
            generation
        )

        self.assertEqual(
            result["decision"],
            "abstained"
        )

        self.assertFalse(
            result["verification_passed"]
        )

        self.assertFalse(
            result["answer_release_allowed"]
        )

        self.assertTrue(
            result["is_abstention"]
        )

        self.assertEqual(
            result["final_answer"],
            CANONICAL_ABSTENTION
        )

        self.assertIsNone(
            result["grounding_coverage"]
        )

        return result


# ==========================================================
# SECTION 1: ACCEPTED ANSWERS
# ==========================================================


class TestAcceptedAnswers(DecisionTestCase):

    def test_single_supported_claim(self):

        generation = create_generation()

        grounding = create_grounding_report(
            generation
        )

        self.assert_accepted(
            generation,
            grounding
        )


    def test_multiple_supported_claims(self):

        generation = create_generation(
            SUPPORTED_ANSWER
            + "\nPassword reuse increases "
            "security risks [S2]."
        )

        grounding = create_grounding_report(
            generation
        )

        self.assert_accepted(
            generation,
            grounding
        )



    def test_supporting_citation_order_independent(self):

        sources = deepcopy(SOURCES)

        sources[1]["content"] = (
            "MFA uses multiple independent "
            "authentication factors."
        )

        generation = create_generation(
            answer=(
                "MFA combines independent "
                "authentication factors [S1][S2]."
            ),
            sources=sources
        )

        grounding = create_grounding_report(
            generation
        )

        grounding["assessments"][0][
            "supporting_source_ids"
        ] = ["S2", "S1"]

        self.assert_accepted(
            generation,
            grounding
        )




    def test_multiple_citations(self):

        sources = deepcopy(SOURCES)

        sources[1]["content"] = (
            "Multifactor authentication requires "
            "multiple independent authentication factors."
        )

        generation = create_generation(
            answer=(
                "MFA combines independent "
                "authentication factors [S1][S2]."
            ),
            sources=sources
        )

        grounding = create_grounding_report(
            generation
        )

        grounding["assessments"][0][
            "supporting_source_ids"
        ] = ["S1", "S2"]

        self.assert_accepted(
            generation,
            grounding
        )





    def test_mixed_abstention_rejected(self):

        generation = create_generation(
            SUPPORTED_ANSWER
            + "\n\n"
            + CANONICAL_ABSTENTION
        )

        grounding = create_grounding_report(
            generation
        )

        self.assert_rejected(
            generation,
            grounding,
            "mixed_abstention_response"
        )




    def test_reordered_assessments(self):

        generation = create_generation(
            SUPPORTED_ANSWER
            + "\nPassword reuse increases "
            "security risks [S2]."
        )

        grounding = create_grounding_report(
            generation
        )

        grounding["assessments"].reverse()

        self.assert_accepted(
            generation,
            grounding
        )


    def test_inputs_not_mutated(self):

        generation = create_generation()

        grounding = create_grounding_report(
            generation
        )

        original_generation = deepcopy(
            generation
        )

        original_grounding = deepcopy(
            grounding
        )

        self.assert_accepted(
            generation,
            grounding
        )

        self.assertEqual(
            generation,
            original_generation
        )

        self.assertEqual(
            grounding,
            original_grounding
        )


    def test_json_serializable_decision(self):

        generation = create_generation()

        grounding = create_grounding_report(
            generation
        )

        result = self.assert_accepted(
            generation,
            grounding
        )

        self.assertEqual(
            json.loads(json.dumps(result)),
            result
        )


# ==========================================================
# SECTION 2: ABSTENTION POLICY
# ==========================================================


class TestAbstentionPolicy(DecisionTestCase):

    def test_empty_retrieval_abstention(self):

        generation = create_generation(
            answer=CANONICAL_ABSTENTION,
            status="insufficient_context",
            finish_reason=None,
            sources=[]
        )

        self.assert_abstained(generation)



    def test_mixed_abstention_whitespace_variation(self):

        modified_abstention = "  \n  ".join(
            CANONICAL_ABSTENTION.split()
        )

        generation = create_generation(
            SUPPORTED_ANSWER
            + "\n\n"
            + modified_abstention
        )

        self.assert_rejected(
            generation,
            None,
            "mixed_abstention_response"
        )



    def test_llm_generated_abstention(self):

        generation = create_generation(
            answer=CANONICAL_ABSTENTION,
            status="insufficient_context"
        )

        self.assert_abstained(generation)


    def test_whitespace_normalized_abstention(self):

        generation = create_generation(
            answer=(
                "\n  "
                + CANONICAL_ABSTENTION.replace(
                    " ",
                    "  "
                )
                + "\n"
            ),
            status="insufficient_context"
        )

        self.assert_abstained(generation)


    def test_abstention_with_extra_fact(self):

        generation = create_generation(
            answer=(
                CANONICAL_ABSTENTION
                + "\nMFA prevents every cyberattack."
            ),
            status="insufficient_context"
        )

        self.assert_rejected(
            generation,
            expected_reason=(
                "invalid_abstention_response"
            )
        )


    def test_abstention_with_citation(self):

        generation = create_generation(
            answer=(
                CANONICAL_ABSTENTION.rstrip(".")
                + " [S1]."
            ),
            status="insufficient_context"
        )

        self.assert_rejected(
            generation,
            expected_reason=(
                "unexpected_abstention_citations"
            )
        )


    def test_abstention_truncated(self):

        generation = create_generation(
            answer=CANONICAL_ABSTENTION,
            status="insufficient_context",
            finish_reason="length"
        )

        self.assert_rejected(
            generation,
            expected_reason=(
                "unsuccessful_abstention_finish"
            )
        )


    def test_abstention_missing_finish_with_sources(self):

        generation = create_generation(
            answer=CANONICAL_ABSTENTION,
            status="insufficient_context",
            finish_reason=None
        )

        self.assert_rejected(
            generation,
            expected_reason=(
                "unsuccessful_abstention_finish"
            )
        )


    def test_abstention_wrong_generation_status(self):

        generation = create_generation(
            answer=CANONICAL_ABSTENTION,
            status="generated"
        )

        self.assert_rejected(
            generation,
            expected_reason=(
                "citation_validation_failed"
            )
        )


# ==========================================================
# SECTION 3: GENERATION VALIDATION
# ==========================================================


class TestGenerationValidation(DecisionTestCase):

    def test_empty_answer(self):

        self.assert_rejected(
            create_generation(answer=""),
            expected_reason="empty_answer"
        )


    def test_whitespace_answer(self):

        self.assert_rejected(
            create_generation(answer=" \n "),
            expected_reason="empty_answer"
        )


    def test_incomplete_generation(self):

        self.assert_rejected(
            create_generation(
                status="incomplete",
                finish_reason="length"
            ),
            expected_reason="incomplete_generation"
        )


    def test_invalid_generation_status(self):

        self.assert_rejected(
            create_generation(status="unknown"),
            expected_reason=(
                "invalid_generation_status"
            )
        )


    def test_unsuccessful_finish(self):

        self.assert_rejected(
            create_generation(
                finish_reason="length"
            ),
            expected_reason=(
                "unsuccessful_generation_finish"
            )
        )


    def test_missing_finish_reason(self):

        self.assert_rejected(
            create_generation(finish_reason=None),
            expected_reason=(
                "unsuccessful_generation_finish"
            )
        )


    def test_invalid_generation_type(self):

        with self.assertRaises(TypeError):

            evaluate_verification_decision(None)


    def test_invalid_answer_type(self):

        generation = create_generation()

        generation["answer"] = 123

        with self.assertRaises(TypeError):

            evaluate_verification_decision(
                generation
            )


    def test_invalid_sources_type(self):

        generation = create_generation()

        generation["sources"] = {}

        with self.assertRaises(TypeError):

            evaluate_verification_decision(
                generation
            )


# ==========================================================
# SECTION 4: STRUCTURAL CITATION POLICY
# ==========================================================


class TestCitationPolicy(DecisionTestCase):

    def test_missing_citations(self):

        self.assert_rejected(
            create_generation(
                "MFA combines independent factors."
            ),
            expected_reason=(
                "citation_validation_failed"
            )
        )


    def test_fabricated_citation(self):

        self.assert_rejected(
            create_generation(
                "MFA combines factors [S99]."
            ),
            expected_reason="invalid_source_ids"
        )



    def test_unsupported_additional_citation(self):

        generation = create_generation(
            "MFA combines independent "
            "authentication factors [S1][S2]."
        )

        grounding = create_grounding_report(
            generation
        )

        grounding["assessments"][0][
            "supporting_source_ids"
        ] = ["S1"]

        result = self.assert_rejected(
            generation,
            grounding,
            "unsupported_additional_citations"
        )

        self.assertEqual(
            result["grounding_coverage"],
            1.0
        )

        self.assertEqual(
            len(result["blocked_claims"]),
            1
        )


    def test_valid_and_invalid_citations(self):

        self.assert_rejected(
            create_generation(
                "MFA combines factors [S1][S99]."
            ),
            expected_reason="unmapped_citations"
        )


    def test_malformed_citation(self):

        self.assert_rejected(
            create_generation(
                "MFA combines factors [S1][Sx]."
            ),
            expected_reason="malformed_citations"
        )


    def test_unassociated_citation(self):

        self.assert_rejected(
            create_generation(
                "[S2]\n\n" + SUPPORTED_ANSWER
            ),
            expected_reason=(
                "unassociated_citations"
            )
        )


    def test_citation_only_answer(self):

        self.assert_rejected(
            create_generation("[S1]"),
            expected_reason="no_claim_candidates"
        )


    def test_citations_without_sources(self):

        self.assert_rejected(
            create_generation(sources=[]),
            expected_reason="invalid_source_ids"
        )


    def test_valid_report_cannot_override_bad_citations(self):

        valid_generation = create_generation()

        grounding = create_grounding_report(
            valid_generation
        )

        invalid_generation = create_generation(
            "MFA combines factors [S99]."
        )

        self.assert_rejected(
            invalid_generation,
            grounding,
            expected_reason="invalid_source_ids"
        )


# ==========================================================
# SECTION 5: GROUNDING STATUS POLICY
# ==========================================================


class TestGroundingStatusPolicy(DecisionTestCase):

    def test_partially_supported_claim(self):

        generation = create_generation()

        grounding = create_grounding_report(
            generation,
            {"C1": "partially_supported"}
        )

        self.assert_rejected(
            generation,
            grounding,
            "grounding_partially_supported"
        )


    def test_unsupported_claim(self):

        generation = create_generation()

        grounding = create_grounding_report(
            generation,
            {"C1": "unsupported"}
        )

        self.assert_rejected(
            generation,
            grounding,
            "grounding_unsupported"
        )


    def test_contradicted_claim(self):

        generation = create_generation()

        grounding = create_grounding_report(
            generation,
            {"C1": "contradicted"}
        )

        self.assert_rejected(
            generation,
            grounding,
            "grounding_contradicted"
        )


    def test_unverifiable_claim(self):

        generation = create_generation()

        grounding = create_grounding_report(
            generation,
            {"C1": "unverifiable"}
        )

        self.assert_rejected(
            generation,
            grounding,
            "grounding_unverifiable"
        )


    def test_uncited_factual_claim(self):

        generation = create_generation(
            SUPPORTED_ANSWER
            + "\nMFA prevents every cyberattack."
        )

        grounding = create_grounding_report(
            generation,
            {"C2": "unsupported"}
        )

        result = self.assert_rejected(
            generation,
            grounding,
            "grounding_unsupported"
        )

        self.assertEqual(
            result["grounding_coverage"],
            0.5
        )

        self.assertEqual(
            result["blocked_claims"][0]["claim_id"],
            "C2"
        )


    def test_ninety_percent_coverage_rejected(self):

        answer = "\n".join(
            [SUPPORTED_ANSWER] * 9
            + [
                "MFA prevents every cyberattack [S1]."
            ]
        )

        generation = create_generation(answer)

        grounding = create_grounding_report(
            generation,
            {"C10": "unsupported"}
        )

        result = self.assert_rejected(
            generation,
            grounding,
            "not_all_factual_claims_supported"
        )

        self.assertEqual(
            result["grounding_coverage"],
            0.9
        )


    def test_semantic_exemption_rejected(self):

        generation = create_generation(
            SUPPORTED_ANSWER
            + "\nMFA prevents every cyberattack."
        )

        grounding = create_grounding_report(
            generation,
            {"C2": "not_applicable"}
        )

        result = self.assert_rejected(
            generation,
            grounding,
            "unconfirmed_semantic_exemption"
        )

        self.assertEqual(
            result["grounding_coverage"],
            1.0
        )


    def test_heading_exemption_rejected(self):

        generation = create_generation(
            "## Authentication\n"
            + SUPPORTED_ANSWER
        )

        grounding = create_grounding_report(
            generation,
            {"C1": "not_applicable"}
        )

        self.assert_rejected(
            generation,
            grounding,
            "unconfirmed_semantic_exemption"
        )


    def test_all_not_applicable_rejected(self):

        generation = create_generation()

        grounding = create_grounding_report(
            generation,
            {"C1": "not_applicable"}
        )

        result = self.assert_rejected(
            generation,
            grounding,
            "no_applicable_factual_claims"
        )

        self.assertIsNone(
            result["grounding_coverage"]
        )



    def test_abstention_does_not_hide_unsupported_fact(self):

        generation = create_generation(
            SUPPORTED_ANSWER
            + "\n"
            + CANONICAL_ABSTENTION
            + "\nMFA prevents every cyberattack."
        )

        result = self.assert_rejected(
            generation,
            None,
            "mixed_abstention_response"
        )

        self.assertIsNone(
            result["grounding_coverage"]
        )

        self.assertEqual(
            result["blocked_claims"],
            []
        )


    def test_multiple_blocked_claims(self):

        generation = create_generation(
            SUPPORTED_ANSWER
            + "\nMFA prevents every attack [S1]."
            + "\nPasswords never expire [S2]."
        )

        grounding = create_grounding_report(
            generation,
            {
                "C2": "unsupported",
                "C3": "unverifiable"
            }
        )

        result = self.assert_rejected(
            generation,
            grounding
        )

        self.assertEqual(
            len(result["blocked_claims"]),
            2
        )

        self.assertIn(
            "grounding_unsupported",
            result["reasons"]
        )

        self.assertIn(
            "grounding_unverifiable",
            result["reasons"]
        )


# ==========================================================
# SECTION 6: REPORT INTEGRITY
# ==========================================================


class TestGroundingReportIntegrity(DecisionTestCase):

    def setUp(self):

        self.generation = create_generation()

        self.grounding = create_grounding_report(
            self.generation
        )


    def reject_modified_report(
        self,
        field,
        value,
        reason
    ):

        grounding = deepcopy(self.grounding)

        grounding[field] = value

        self.assert_rejected(
            self.generation,
            grounding,
            reason
        )



    def test_boolean_grounding_coverage(self):

        generation = create_generation()

        grounding = create_grounding_report(
            generation
        )

        grounding["grounding_coverage"] = True

        self.assert_rejected(
            generation,
            grounding,
            "grounding_metric_mismatch:grounding_coverage"
        )


    def test_boolean_status_count(self):

        generation = create_generation()

        grounding = create_grounding_report(
            generation
        )

        grounding["status_counts"][
            "supported"
        ] = True

        self.assert_rejected(
            generation,
            grounding,
            "grounding_status_counts_mismatch"
        )


    def test_float_supported_claim_count(self):

        generation = create_generation()

        grounding = create_grounding_report(
            generation
        )

        grounding["supported_claim_count"] = 1.0

        self.assert_rejected(
            generation,
            grounding,
            "grounding_metric_mismatch:supported_claim_count"
        )


    def test_missing_required_metric(self):

        generation = create_generation()

        grounding = create_grounding_report(
            generation
        )

        del grounding["grounding_coverage"]

        self.assert_rejected(
            generation,
            grounding,
            "grounding_metric_mismatch:grounding_coverage"
        )


    def test_integer_all_supported_flag(self):

        generation = create_generation()

        grounding = create_grounding_report(
            generation
        )

        grounding[
            "all_applicable_claims_supported"
        ] = 1

        self.assert_rejected(
            generation,
            grounding,
            "grounding_metric_mismatch:all_applicable_claims_supported"
        )



    def test_missing_grounding_report(self):

        self.assert_rejected(
            self.generation,
            expected_reason=(
                "missing_grounding_report"
            )
        )


    def test_invalid_grounding_report_type(self):

        self.assert_rejected(
            self.generation,
            [],
            "missing_grounding_report"
        )


    def test_incomplete_grounding(self):

        self.reject_modified_report(
            "verification_status",
            "skipped",
            "grounding_verification_incomplete"
        )


    def test_failed_response_validation(self):

        self.reject_modified_report(
            "response_validation_passed",
            False,
            "grounding_response_validation_failed"
        )


    def test_claim_count_mismatch(self):

        self.reject_modified_report(
            "claim_count",
            99,
            "grounding_claim_count_mismatch"
        )


    def test_assessment_count_mismatch(self):

        self.reject_modified_report(
            "assessment_count",
            0,
            "grounding_assessment_count_mismatch"
        )


    def test_semantic_verification_not_performed(self):

        self.reject_modified_report(
            "semantic_verification_performed",
            False,
            "semantic_verification_not_performed"
        )


    def test_semantic_validation_failed(self):

        self.reject_modified_report(
            "semantic_response_validation_passed",
            False,
            "semantic_response_validation_failed"
        )


    def test_invalid_assessments_type(self):

        self.reject_modified_report(
            "assessments",
            {},
            "invalid_grounding_assessments"
        )


    def test_invalid_methods_type(self):

        self.reject_modified_report(
            "assessment_methods",
            [],
            "invalid_assessment_methods"
        )


    def test_missing_assessment_method(self):

        self.reject_modified_report(
            "assessment_methods",
            {},
            "assessment_method_coverage_mismatch"
        )


    def test_extra_assessment_method(self):

        self.reject_modified_report(
            "assessment_methods",
            {
                "C1": "semantic",
                "C99": "semantic"
            },
            "assessment_method_coverage_mismatch"
        )


    def test_missing_assessment(self):

        self.reject_modified_report(
            "assessments",
            [],
            "invalid_grounding_report"
        )


    def test_duplicate_assessment(self):

        self.reject_modified_report(
            "assessments",
            self.grounding["assessments"] * 2,
            "invalid_grounding_report"
        )


    def test_unknown_claim_identifier(self):

        assessments = deepcopy(
            self.grounding["assessments"]
        )

        assessments[0]["claim_id"] = "C99"

        self.reject_modified_report(
            "assessments",
            assessments,
            "invalid_grounding_report"
        )


    def test_fabricated_supporting_source(self):

        assessments = deepcopy(
            self.grounding["assessments"]
        )

        assessments[0][
            "supporting_source_ids"
        ] = ["S99"]

        self.reject_modified_report(
            "assessments",
            assessments,
            "invalid_grounding_report"
        )


    def test_unassociated_supporting_source(self):

        assessments = deepcopy(
            self.grounding["assessments"]
        )

        assessments[0][
            "supporting_source_ids"
        ] = ["S2"]

        self.reject_modified_report(
            "assessments",
            assessments,
            "invalid_grounding_report"
        )


    def test_supported_without_supporting_sources(self):

        assessments = deepcopy(
            self.grounding["assessments"]
        )

        assessments[0][
            "supporting_source_ids"
        ] = []

        self.reject_modified_report(
            "assessments",
            assessments,
            "invalid_grounding_report"
        )


    def test_invalid_grounding_status(self):

        assessments = deepcopy(
            self.grounding["assessments"]
        )

        assessments[0][
            "grounding_status"
        ] = "unknown"

        self.reject_modified_report(
            "assessments",
            assessments,
            "invalid_grounding_report"
        )


    def test_status_counts_tampering(self):

        counts = deepcopy(
            self.grounding["status_counts"]
        )

        counts["supported"] = 99

        self.reject_modified_report(
            "status_counts",
            counts,
            "grounding_status_counts_mismatch"
        )


    def test_grounding_coverage_tampering(self):

        self.reject_modified_report(
            "grounding_coverage",
            0.5,
            "grounding_metric_mismatch:"
            "grounding_coverage"
        )


    def test_supported_count_tampering(self):

        self.reject_modified_report(
            "supported_claim_count",
            99,
            "grounding_metric_mismatch:"
            "supported_claim_count"
        )


    def test_applicable_count_tampering(self):

        self.reject_modified_report(
            "applicable_claim_count",
            99,
            "grounding_metric_mismatch:"
            "applicable_claim_count"
        )


    def test_all_supported_flag_tampering(self):

        self.reject_modified_report(
            "all_applicable_claims_supported",
            False,
            "grounding_metric_mismatch:"
            "all_applicable_claims_supported"
        )


# ==========================================================
# SECTION 7: ASSESSMENT PROVENANCE
# ==========================================================


class TestAssessmentProvenance(DecisionTestCase):

    def test_factual_claim_marked_deterministic(self):

        generation = create_generation()

        grounding = create_grounding_report(
            generation
        )

        grounding["assessment_methods"][
            "C1"
        ] = "deterministic"

        self.assert_rejected(
            generation,
            grounding,
            "invalid_assessment_provenance"
        )


    def test_unknown_assessment_method(self):

        generation = create_generation()

        grounding = create_grounding_report(
            generation
        )

        grounding["assessment_methods"][
            "C1"
        ] = "unknown"

        self.assert_rejected(
            generation,
            grounding,
            "unknown_assessment_method"
        )



    def test_abstention_marked_semantic(self):

        generation = create_generation(
            SUPPORTED_ANSWER
            + "\n"
            + CANONICAL_ABSTENTION
        )

        grounding = create_grounding_report(
            generation
        )

        grounding["assessment_methods"][
            "C2"
        ] = "semantic"

        self.assert_rejected(
            generation,
            grounding,
            "mixed_abstention_response"
        )




    def test_deterministic_reasoning_tampering(self):

        generation = create_generation(
            SUPPORTED_ANSWER
            + "\n"
            + CANONICAL_ABSTENTION
        )

        grounding = create_grounding_report(
            generation
        )

        grounding["assessments"][1][
            "reasoning"
        ] = "Modified deterministic reasoning."

        self.assert_rejected(
            generation,
            grounding,
            "mixed_abstention_response"
        )



    def test_false_deterministic_exemption(self):

        generation = create_generation(
            SUPPORTED_ANSWER
            + "\nMFA prevents every cyberattack."
        )

        grounding = create_grounding_report(
            generation,
            {"C2": "not_applicable"}
        )

        grounding["assessment_methods"][
            "C2"
        ] = "deterministic"

        self.assert_rejected(
            generation,
            grounding,
            "invalid_deterministic_assessment"
        )


# ==========================================================
# SECTION 8: DECISION CONSTRUCTION
# ==========================================================


class TestDecisionConstruction(unittest.TestCase):

    def test_accepted_preserves_answer(self):

        result = build_decision(
            decision="accepted",
            answer="Original answer",
            reasons=["verified"]
        )

        self.assertEqual(
            result["final_answer"],
            "Original answer"
        )


    def test_rejected_replaces_answer(self):

        result = build_decision(
            decision="rejected",
            answer="Unverified original answer",
            reasons=["unsupported"]
        )

        self.assertEqual(
            result["final_answer"],
            VERIFICATION_FAILURE_RESPONSE
        )


    def test_abstained_replaces_answer(self):

        result = build_decision(
            decision="abstained",
            answer="Original answer",
            reasons=["insufficient_context"]
        )

        self.assertEqual(
            result["final_answer"],
            CANONICAL_ABSTENTION
        )


    def test_duplicate_reasons_removed(self):

        result = build_decision(
            decision="rejected",
            answer="Original answer",
            reasons=["A", "B", "A", "B"]
        )

        self.assertEqual(
            result["reasons"],
            ["A", "B"]
        )


    def test_unknown_decision_rejected(self):

        with self.assertRaises(ValueError):

            build_decision(
                decision="unknown",
                answer="Original answer",
                reasons=[]
            )


# ==========================================================
# TEST EXECUTION
# ==========================================================


if __name__ == "__main__":

    print("=" * 75)

    print("VERIFICATION DECISION ENGINE TESTS")

    print("=" * 75)

    loader = unittest.TestLoader()

    suite = unittest.TestSuite()

    test_classes = [
        TestAcceptedAnswers,
        TestAbstentionPolicy,
        TestGenerationValidation,
        TestCitationPolicy,
        TestGroundingStatusPolicy,
        TestGroundingReportIntegrity,
        TestAssessmentProvenance,
        TestDecisionConstruction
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
            "All verification decision engine "
            "tests passed."
        )

    print("=" * 75)

    if not result.wasSuccessful():

        raise SystemExit(1)
