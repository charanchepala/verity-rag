
import json

from copy import deepcopy
from time import perf_counter

from app.database import SessionLocal
from app.retrieval.hybrid_search import hybrid_search
from app.generation.context_builder import build_context
from app.generation.verification_service import (
    verify_generated_answer
)
from app.rag.pipeline import enforce_release_policy


from app.retrieval.benchmark import (
    LEGACY_BENCHMARK_DOCUMENT_ID,
)


# Intentionally uses the legacy benchmark to test split evidence.
DOCUMENT_ID = LEGACY_BENCHMARK_DOCUMENT_ID

QUESTION = (
    "What is the difference between "
    "authentication and authorization?"
)

TOP_K = 3


def print_section(title, data):

    print("\n" + "=" * 80)
    print(title)
    print("=" * 80)

    print(
        json.dumps(
            data,
            indent=4,
            ensure_ascii=False,
            default=str
        )
    )


def main():

    start = perf_counter()

    print("=" * 80)
    print("VERITYRAG - LIVE COMBINED EVIDENCE VERIFICATION")
    print("=" * 80)

    print("\nQuestion:", QUESTION)
    print("Generation mode: Fixed test answer")
    print("Verification mode: Live semantic verification")

    # Stage 1: Retrieve actual evidence

    with SessionLocal() as db:

        retrieved_chunks = hybrid_search(
            db=db,
            question=QUESTION,
            document_id=DOCUMENT_ID,
            top_k=TOP_K
        )

    context_result = build_context(retrieved_chunks)

    sources = context_result["sources"]

    print_section(
        "STAGE 1 - SOURCE METADATA",
        [
            {
                "source_id": source["source_id"],
                "document_id": source["document_id"],
                "page_number": source["page_number"],
                "chunk_index": source["chunk_index"],
            }
            for source in sources
        ]
    )

    # Stage 2: Locate required evidence dynamically

    authentication_sources = [
        source
        for source in sources
        if (
            str(source["document_id"]) == DOCUMENT_ID
            and source["page_number"] == 4
            and source["chunk_index"] == 6
        )
    ]

    continuation_sources = [
        source
        for source in sources
        if (
            str(source["document_id"]) == DOCUMENT_ID
            and source["page_number"] == 5
            and source["chunk_index"] == 7
        )
    ]

    if (
        len(authentication_sources) != 1
        or len(continuation_sources) != 1
    ):
        raise AssertionError(
            "Required evidence chunks were not retrieved "
            "exactly once."
        )

    authentication_source = authentication_sources[0]
    continuation_source = continuation_sources[0]

    authentication_id = authentication_source["source_id"]
    continuation_id = continuation_source["source_id"]

    authentication_content = " ".join(
        authentication_source["content"].split()
    )

    continuation_content = " ".join(
        continuation_source["content"].split()
    )

    assert (
        "Authentication establishes who or what "
        "is requesting access."
        in authentication_content
    )

    assert (
        authentication_content.endswith(
            "Authorization determines what"
        )
    )

    assert (
        "an authenticated identity is allowed to do."
        in continuation_content
    )

    print("\nRequired evidence preflight: PASSED")

    print(
        "Authentication source:",
        authentication_id
    )

    print(
        "Authorization continuation:",
        continuation_id
    )

    # Stage 3: Construct fixed generation fixture

    answer = (
        "Authentication establishes who or what "
        f"is requesting access [{authentication_id}]. "
        "Authorization determines what an authenticated "
        "identity is allowed to do "
        f"[{authentication_id}][{continuation_id}]."
    )

    generation_result = {
        "question": QUESTION,
        "answer": answer,
        "sources": sources,
        "source_count": len(sources),
        "status": "generated",
        "provider": None,
        "model": None,
        "finish_reason": "stop",
        "usage": {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
        },
    }

    print_section(
        "STAGE 2 - FIXED GENERATION FIXTURE",
        {
            "answer": answer,
            "source_count": len(sources),
            "generation_api_requests": 0,
        }
    )

    # Stage 4: Execute actual verification

    verification_result = verify_generated_answer(
        generation_result=deepcopy(generation_result)
    )

    print_section(
        "STAGE 3 - LIVE VERIFICATION RESULT",
        verification_result
    )

    # Stage 5: Enforce actual release policy

    release_result = enforce_release_policy(
        generation_result=generation_result,
        verification_result=verification_result
    )

    print_section(
        "STAGE 4 - RELEASE POLICY RESULT",
        {
            "execution_status":
                release_result.get("execution_status"),

            "decision":
                release_result.get("decision"),

            "verification_passed":
                release_result.get("verification_passed"),

            "answer_release_allowed":
                release_result.get("answer_release_allowed"),

            "final_answer":
                release_result.get("final_answer"),

            "grounding_coverage":
                release_result.get("grounding_coverage"),

            "reasons":
                release_result.get("reasons"),

            "failure_code":
                release_result.get("failure_code"),
        }
    )

    # Stage 6: Validate actual claim assessments

    report = (
        verification_result.get("grounding_report")
        or {}
    )

    assessments = report.get("assessments", [])

    assessment_by_id = {
        assessment["claim_id"]: assessment
        for assessment in assessments
    }

    claim_1 = assessment_by_id.get("C1", {})
    claim_2 = assessment_by_id.get("C2", {})

    expected_claim_1_sources = {
        authentication_id
    }

    expected_claim_2_sources = {
        authentication_id,
        continuation_id
    }

    status_counts = report.get("status_counts", {})

    checks = {

        "Verification execution completed": (
            verification_result.get("execution_status")
            == "completed"
        ),

        "Verification decision accepted": (
            verification_result.get("decision")
            == "accepted"
        ),

        "Verification passed": (
            verification_result.get("verification_passed")
            is True
        ),

        "Answer release allowed": (
            verification_result.get("answer_release_allowed")
            is True
        ),

        "Grounding attempted": (
            verification_result.get("grounding_attempted")
            is True
        ),

        "Grounding completed": (
            verification_result.get("grounding_completed")
            is True
        ),

        "Complete grounding coverage": (
            verification_result.get("grounding_coverage")
            == 1.0
        ),

        "No blocked claims": (
            verification_result.get("blocked_claims")
            == []
        ),

        "Exactly two claims identified": (
            report.get("claim_count") == 2
        ),

        "Exactly two assessments": (
            len(assessments) == 2
        ),

        "Claim C1 supported": (
            claim_1.get("grounding_status")
            == "supported"
        ),

        "Claim C1 correct supporting evidence": (
            set(claim_1.get("supporting_source_ids", []))
            == expected_claim_1_sources
        ),

        "Claim C2 supported": (
            claim_2.get("grounding_status")
            == "supported"
        ),

        "Claim C2 complete combined evidence": (
            set(claim_2.get("supporting_source_ids", []))
            == expected_claim_2_sources
        ),

        "No contradicting evidence": (
            len(assessments) == 2
            and all(
                assessment.get("contradicting_source_ids")
                == []
                for assessment in assessments
            )
        ),

        "All claims supported": (
            status_counts.get("supported") == 2
            and report.get(
                "all_applicable_claims_supported"
            ) is True
        ),

        "Grounding response validation passed": (
            report.get("response_validation_passed")
            is True
        ),

        "Semantic verification performed": (
            report.get("semantic_verification_performed")
            is True
        ),

        "Complete verification token accounting": (
            report.get("usage_complete")
            is True
        ),

        "Single grounding API request": (
            report.get("llm_request_count") == 1
        ),

        "Release guard accepted answer": (
            release_result.get("decision") == "accepted"
            and release_result.get(
                "answer_release_allowed"
            ) is True
        ),

        "Released answer unchanged": (
            release_result.get("final_answer") == answer
        ),
    }

    print("\n" + "=" * 80)
    print("VALIDATION CHECKS")
    print("=" * 80)

    passed = 0

    for name, successful in checks.items():

        print(
            f"{name:<48}"
            f"{'PASSED' if successful else 'FAILED'}"
        )

        if successful:
            passed += 1

    total = len(checks)

    successful = (
        total == 22
        and passed == total
    )

    print_section(
        "COMBINED EVIDENCE VERIFICATION SUMMARY",
        {
            "checks_passed": passed,
            "total_checks": total,
            "claim_count": report.get("claim_count"),
            "supported_claim_count":
                report.get("supported_claim_count"),
            "grounding_coverage":
                verification_result.get("grounding_coverage"),
            "generation_api_requests": 0,
            "grounding_api_requests":
                report.get("llm_request_count"),
            "verification_usage":
                report.get("usage"),
            "release_allowed":
                release_result.get("answer_release_allowed"),
            "elapsed_seconds":
                round(perf_counter() - start, 4),
            "final_result":
                "PASSED" if successful else "FAILED",
        }
    )

    raise SystemExit(0 if successful else 1)


if __name__ == "__main__":
    main()
