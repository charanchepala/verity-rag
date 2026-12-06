
import json

from app.database import SessionLocal
from app.rag.pipeline import run_rag_pipeline
from app.generation.constants import CANONICAL_ABSTENTION
from app.generation.verification_decision import (
    VERIFICATION_FAILURE_RESPONSE
)


from app.retrieval.benchmark import (
    UPGRADED_BENCHMARK_DOCUMENT_ID,
)


DOCUMENT_ID = UPGRADED_BENCHMARK_DOCUMENT_ID

QUESTION = "What is multifactor authentication?"

TOP_K = 3


def main():
    print("=" * 80)
    print("VERITYRAG - LIVE VERIFIED PIPELINE TEST")
    print("=" * 80)

    print(f"\nQuestion: {QUESTION}")
    print(f"Document ID: {DOCUMENT_ID}")
    print(f"Requested top_k: {TOP_K}")

    with SessionLocal() as db:
        result = run_rag_pipeline(
            db=db,
            question=QUESTION,
            document_id=DOCUMENT_ID,
            top_k=TOP_K
        )

    print("\n" + "=" * 80)
    print("COMPLETE PIPELINE RESPONSE")
    print("=" * 80)

    print(
        json.dumps(
            result,
            indent=4,
            ensure_ascii=False,
            default=str
        )
    )

    print("\n" + "=" * 80)
    print("LIVE VALIDATION")
    print("=" * 80)

    verification = result["verification"]

    checks = {
        "Pipeline status verified":
            result["status"] == "verified",

        "Generation completed":
            result["generation_status"] == "generated",

        "Verification execution completed":
            verification["execution_status"] == "completed",

        "Verification decision accepted":
            verification["decision"] == "accepted",

        "Verification passed":
            verification["verification_passed"] is True,

        "Answer release allowed":
            verification["answer_release_allowed"] is True,

        "Grounding attempted":
            verification["grounding_attempted"] is True,

        "Grounding completed":
            verification["grounding_completed"] is True,

        "Complete grounding coverage":
            verification["grounding_coverage"] == 1.0,

        "No blocked claims":
            verification["blocked_claim_count"] == 0,

        "Answer is not empty":
            bool(result["answer"].strip()),

        "Answer is not an abstention":
            result["answer"] != CANONICAL_ABSTENTION,

        "Answer is not a verification fallback":
            result["answer"] != VERIFICATION_FAILURE_RESPONSE,

        "Supporting sources released":
            result["source_count"] > 0,

        "Source count consistent":
            result["source_count"] == len(result["sources"]),

        "Correct retrieval document":
            result["retrieval"]["document_id"] == DOCUMENT_ID,

        "Correct requested top_k":
            result["retrieval"]["requested_top_k"] == TOP_K,

        "Complete token accounting":
            result["total_usage"]["usage_complete"] is True,
    }

    passed = 0

    for name, successful in checks.items():
        status = "PASSED" if successful else "FAILED"

        print(f"{name:<45} {status}")

        if successful:
            passed += 1

    print("\n" + "=" * 80)
    print("LIVE TEST SUMMARY")
    print("=" * 80)

    print(f"Checks passed: {passed}/{len(checks)}")
    print(f"Pipeline status: {result['status']}")
    print(f"Verification decision: {verification['decision']}")
    print(f"Grounding coverage: {verification['grounding_coverage']}")
    print(f"Verification method: {verification['verification_method']}")
    print(f"Released sources: {result['source_count']}")
    print(f"Token usage: {result['total_usage']}")
    print(f"Latency: {result['latency']}")

    if passed != len(checks):
        print("\nFinal result: FAILED")
        raise SystemExit(1)

    print("\nFinal result: PASSED")
    print("Live verified pipeline test passed.")


if __name__ == "__main__":
    main()
