
import argparse
import json
import re
from time import perf_counter

from app.database import SessionLocal

from app.retrieval.benchmark import (
    UPGRADED_BENCHMARK_DOCUMENT_ID,
)

from app.rag.pipeline import run_rag_pipeline


TOP_K = 3

SCENARIOS = {
    "auth": {
        "question": (
            "What is the difference between "
            "authentication and authorization?"
        ),
        "expected_sources": {
            6: {
                "page_number": 4,
                "page_end": 4,
                "required_texts": [
                    "Authentication establishes who or what is requesting access.",
                ],
            },
            7: {
                "page_number": 4,
                "page_end": 5,
                "required_texts": [
                    "Authorization determines what an authenticated identity is allowed to do.",
                ],
            },
        },
    },
    "ml": {
        "question": (
            "What are the purposes of the training, "
            "validation and test sets?"
        ),
        "expected_sources": {
            10: {
                "page_number": 5,
                "page_end": 6,
                "required_texts": [
                    "The training set is used to fit model parameters.",
                ],
            },
            11: {
                "page_number": 6,
                "page_end": 6,
                "required_texts": [
                    "The validation set helps select configurations and tune hyperparameters.",
                    "The test set provides a final estimate of performance on data not used during model selection.",
                ],
            },
        },
    },
}


def parse_arguments():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--scenario",
        choices=tuple(SCENARIOS),
        default="auth",
    )

    parser.add_argument(
        "--preflight",
        action="store_true",
    )

    return parser.parse_args()


def run_preflight(scenario_name, scenario):

    print("=" * 75)
    print("SCENARIO PREFLIGHT")
    print("=" * 75)

    print("Scenario:", scenario_name)
    print("Question:", scenario["question"])
    print("Document:", UPGRADED_BENCHMARK_DOCUMENT_ID)
    print("Top K:", TOP_K)

    for index, expected in scenario["expected_sources"].items():

        print(
            f"Required chunk: {index} | "
            f"Pages: {expected['page_number']}-"
            f"{expected['page_end']}"
        )

        for text in expected["required_texts"]:
            print("Required evidence:", text)

    print("External API requests: 0")
    print("Database modifications: 0")
    print("Configuration preflight: PASSED")

    return 0


def normalize_text(value):

    return " ".join(value.split())


def main():

    args = parse_arguments()

    scenario = SCENARIOS[args.scenario]

    question = scenario["question"]

    expected_sources = scenario["expected_sources"]

    if args.preflight:

        return run_preflight(args.scenario, scenario)


    db = SessionLocal()

    checks = []

    def check(name, condition):

        passed = bool(condition)

        checks.append((name, passed))

        print(
            f"[{'PASS' if passed else 'FAIL'}] "
            f"{name}"
        )

    try:

        print("=" * 75)
        print("VERITYRAG - LIVE CROSS-PAGE PIPELINE")
        print("=" * 75)

        print("Scenario:", args.scenario)
        print("Question:", question)
        print("Document:", UPGRADED_BENCHMARK_DOCUMENT_ID)
        print("Top K:", TOP_K)

        started = perf_counter()

        result = run_rag_pipeline(
            db=db,
            question=question,
            document_id=UPGRADED_BENCHMARK_DOCUMENT_ID,
            top_k=TOP_K,
        )

        elapsed = perf_counter() - started

        print("\nCOMPLETE PIPELINE RESPONSE")
        print("-" * 75)

        print(
            json.dumps(
                result,
                indent=2,
                ensure_ascii=False,
                default=str,
            )
        )

        sources = result.get("sources", [])
        verification = result.get("verification", {})

        print("\nRELEASED ANSWER")
        print("-" * 75)
        print(result.get("answer"))

        print("\nRELEASED SOURCE INVENTORY")
        print("-" * 75)

        for source in sources:

            print(
                f"\nSource: {source.get('source_id')} | "
                f"Chunk: {source.get('chunk_index')} | "
                f"Pages: {source.get('page_number')}-"
                f"{source.get('page_end')}"
            )

            print(source.get("content"))

        print("\nACCEPTANCE CHECKS")
        print("-" * 75)

        check(
            "Pipeline status is verified",
            result.get("status") == "verified",
        )

        check(
            "Generation status is generated",
            result.get("generation_status") == "generated",
        )

        check(
            "Generation completed normally",
            result.get("finish_reason") == "stop",
        )

        check(
            "Released answer is nonempty",
            isinstance(result.get("answer"), str)
            and bool(result["answer"].strip()),
        )

        check(
            "Released sources exist",
            isinstance(sources, list)
            and bool(sources),
        )

        check(
            "Released source count is consistent",
            result.get("source_count") == len(sources),
        )

        check(
            "All sources belong to upgraded document",
            bool(sources)
            and all(
                str(source.get("document_id"))
                == UPGRADED_BENCHMARK_DOCUMENT_ID
                for source in sources
            ),
        )

        source_ids = [
            source.get("source_id")
            for source in sources
        ]

        check(
            "Released source identifiers are unique",
            bool(source_ids)
            and all(
                isinstance(source_id, str)
                and source_id
                for source_id in source_ids
            )
            and len(source_ids) == len(set(source_ids)),
        )

        source_by_index = {
            source.get("chunk_index"): source
            for source in sources
        }

        for index, expected in expected_sources.items():

            source = source_by_index.get(index)

            check(
                f"Required chunk {index} released",
                source is not None,
            )

            check(
                f"Chunk {index} page provenance correct",
                source is not None
                and source.get("page_number")
                == expected["page_number"]
                and source.get("page_end")
                == expected["page_end"],
            )

            check(
                f"Chunk {index} contains complete evidence",
                source is not None
                and all(
                    normalize_text(text)
                    in normalize_text(source.get("content", ""))
                    for text in expected["required_texts"]
                ),
            )

        check(
            "Returned question matches selected scenario",
            result.get("question") == question,
        )

        check(
            "Released chunk indices are unique",
            len(source_by_index) == len(sources),
        )

        answer = result.get("answer", "")

        cited_ids = set(
            re.findall(
                r"\[(S\d+)\]",
                answer if isinstance(answer, str) else "",
            )
        )

        check(
            "Citations match released sources",
            bool(cited_ids)
            and cited_ids == set(source_ids),
        )

        expected_verification = {
            "execution_status": "completed",
            "decision": "accepted",
            "verification_passed": True,
            "answer_release_allowed": True,
            "is_abstention": False,
            "grounding_attempted": True,
            "grounding_completed": True,
            "grounding_coverage": 1.0,
            "blocked_claim_count": 0,
            "verification_method": "semantic",
            "failure_code": None,
            "failure_stage": None,
        }

        for key, expected_value in expected_verification.items():

            check(
                f"Verification {key} is correct",
                key in verification
                and verification[key] == expected_value
                and type(verification[key]) is type(expected_value),
            )

        claim_count = verification.get("claim_count")

        status_counts = verification.get("status_counts", {})

        check(
            "All factual claims supported",
            type(claim_count) is int
            and claim_count > 0
            and status_counts.get("supported") == claim_count,
        )

        check(
            "No non-supported grounding statuses",
            all(
                status_counts.get(status) == 0
                for status in (
                    "partially_supported",
                    "unsupported",
                    "contradicted",
                    "not_applicable",
                    "unverifiable",
                )
            ),
        )

        print("\nVERIFICATION METADATA")
        print("-" * 75)

        print(
            json.dumps(
                verification,
                indent=2,
                ensure_ascii=False,
                default=str,
            )
        )

        passed = sum(
            condition for _, condition in checks
        )

        failed = len(checks) - passed

        print("\n" + "=" * 75)
        print("LIVE CROSS-PAGE TEST SUMMARY")
        print("=" * 75)

        print("Checks executed:", len(checks))
        print(f"Checks passed: {passed}/{len(checks)}")
        print("Checks failed:", failed)
        print(f"Elapsed time: {elapsed:.4f} seconds")

        if failed:

            print("\nFAILED CHECKS:")

            for name, condition in checks:

                if not condition:
                    print("-", name)

        print(
            "\nAutomated result:",
            "PASSED" if failed == 0 else "FAILED",
        )

        print(
            "Manual citation and factual "
            "grounding review: REQUIRED"
        )

        return 0 if failed == 0 else 1

    finally:

        db.close()


if __name__ == "__main__":

    raise SystemExit(main())
