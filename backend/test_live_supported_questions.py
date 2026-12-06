
import json
from time import perf_counter

from app.database import SessionLocal
from app.rag.pipeline import run_rag_pipeline
from app.generation.constants import CANONICAL_ABSTENTION
from app.generation.verification_decision import (
    VERIFICATION_FAILURE_RESPONSE
)
from app.generation.citation_validator import extract_citations

from test_live_retrieval_preflight import (
    DOCUMENT_ID,
    TOP_K,
    TEST_CASES
)


def validate_result(result):
    verification = result["verification"]
    retrieval = result["retrieval"]
    usage = result["total_usage"]

    cited_ids = set(extract_citations(result["answer"]))

    released_ids = {
        source["source_id"]
        for source in result["sources"]
    }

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

        "Not an abstention":
            verification["is_abstention"] is False,

        "Grounding attempted":
            verification["grounding_attempted"] is True,

        "Grounding completed":
            verification["grounding_completed"] is True,

        "Complete grounding coverage":
            verification["grounding_coverage"] == 1.0,

        "No blocked claims":
            verification["blocked_claim_count"] == 0,

        "Claims identified": (
            (verification.get("claim_count") or 0) > 0
        ),

        "All claims supported": (
            (verification.get("claim_count") or 0) > 0
            and (
                verification.get("status_counts") or {}
            ).get("supported", 0)
            == verification["claim_count"]
        ),

        "Answer not empty":
            bool(result["answer"].strip()),

        "No fallback response":
            result["answer"] not in {
                CANONICAL_ABSTENTION,
                VERIFICATION_FAILURE_RESPONSE
            },

        "Supporting sources released":
            result["source_count"] > 0,

        "Source count consistent":
            result["source_count"] == len(result["sources"]),

        "Citations match released sources":
            bool(cited_ids) and cited_ids == released_ids,

        "Sources belong to requested document": (
            bool(result["sources"])
            and all(
                str(source["document_id"]) == DOCUMENT_ID
                for source in result["sources"]
            )
        ),

        "Correct retrieval document":
            retrieval["document_id"] == DOCUMENT_ID,

        "Correct requested top_k":
            retrieval["requested_top_k"] == TOP_K,

        "Complete token accounting":
            usage["usage_complete"] is True,
    }

    return checks


def main():
    print("=" * 80)
    print("VERITYRAG - LIVE SUPPORTED QUESTIONS")
    print("=" * 80)

    start_time = perf_counter()

    results = []

    with SessionLocal() as db:
        for case in TEST_CASES:
            print("\n" + "=" * 80)
            print(f"TEST: {case['id']}")
            print(f"QUESTION: {case['question']}")
            print("=" * 80)

            result = run_rag_pipeline(
                db=db,
                question=case["question"],
                document_id=DOCUMENT_ID,
                top_k=TOP_K
            )

            print("\nCOMPLETE RESPONSE:")

            print(
                json.dumps(
                    result,
                    indent=4,
                    ensure_ascii=False,
                    default=str
                )
            )

            print("\nVALIDATION CHECKS:")

            checks = validate_result(result)

            passed = sum(
                bool(successful)
                for successful in checks.values()
            )

            for name, successful in checks.items():
                status = (
                    "PASSED" if successful else "FAILED"
                )

                print(f"{name:<45} {status}")

            verification = result["verification"]

            results.append({
                "test_id": case["id"],
                "passed": passed,
                "total": len(checks),
                "status": result["status"],
                "claim_count": verification["claim_count"],
                "source_count": result["source_count"],
                "grounding_requests":
                    verification["llm_request_count"],
                "total_tokens":
                    result["total_usage"]["total_tokens"],
                "latency":
                    result["latency"]["total_seconds"]
            })

            print(f"\nChecks passed: {passed}/{len(checks)}")

            if passed != len(checks):
                print(
                    "\nStopping remaining live tests "
                    "to conserve API quota."
                )
                break

    elapsed = perf_counter() - start_time

    print("\n" + "=" * 80)
    print("LIVE SUPPORTED QUESTIONS SUMMARY")
    print("=" * 80)

    for item in results:
        print(
            json.dumps(
                item,
                indent=4,
                default=str
            )
        )

    completed = len(results)

    successful_tests = sum(
        item["passed"] == item["total"]
        for item in results
    )

    passed_checks = sum(
        item["passed"]
        for item in results
    )

    total_checks = sum(
        item["total"]
        for item in results
    )

    print(f"\nTests executed: {completed}/{len(TEST_CASES)}")
    print(f"Tests passed: {successful_tests}/{len(TEST_CASES)}")
    print(f"Checks passed: {passed_checks}/{total_checks}")
    print(f"Total execution time: {elapsed:.4f}s")

    if successful_tests != len(TEST_CASES):
        print("Final result: FAILED")
        raise SystemExit(1)

    print("Manual answer assessment: PENDING")
    print("Final result: PASSED")


if __name__ == "__main__":
    main()
