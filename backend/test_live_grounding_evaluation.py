
import argparse
import json

from copy import deepcopy
from time import perf_counter, sleep
from unittest.mock import patch

from app.generation import grounding_verifier

from grounding_evaluation_cases import (
    EVALUATION_CASES
)

from app.generation.claim_evidence_mapper import (
    map_claims_to_evidence
)

from app.generation.deterministic_grounding import (
    classify_deterministic_claim
)

from app.generation.grounding_verifier import (
    prepare_grounding_batches,
    calculate_grounding_metrics
)

from app.generation.hybrid_grounding_verifier import (
    verify_hybrid_grounding
)

from app.generation.grounding_response_parser import (
    parse_grounding_response
)

from app.generation.verification_decision import (
    evaluate_verification_decision
)


BATCH_SIZE = 4
EXPECTED_CASE_COUNT = 20
REQUEST_INTERVAL_SECONDS = 65


# ==========================================================
# VALIDATION HELPERS
# ==========================================================


def require(condition, message):

    if not condition:

        raise RuntimeError(message)


def print_section(title):

    print("\n" + "=" * 75)
    print(title)
    print("=" * 75)


def normalize_claim_text(text):

    return " ".join(
        text.strip().rstrip(".").split()
    )


# ==========================================================
# PREPARE INDEPENDENT EVALUATION CASES
# ==========================================================


def prepare_evaluation_case(case):

    case_id = case["case_id"]

    fixture_claim = case["claim"]

    sources = deepcopy(
        fixture_claim["evidence"]
    )

    require(
        bool(sources),
        f"{case_id}: Missing fixture evidence."
    )

    # Isolate document and chunk identities between
    # independent evaluation cases while preserving
    # relationships within each individual case.

    for source in sources:

        source["document_id"] = (
            f"{case_id}:{source['document_id']}"
        )

        source["chunk_id"] = (
            f"{case_id}:{source['chunk_id']}"
        )

    source_ids = [
        source["source_id"]
        for source in sources
    ]

    require(
        len(source_ids) == len(set(source_ids)),
        f"{case_id}: Duplicate source identifiers."
    )

    citations = "".join(
        f"[{source_id}]"
        for source_id in source_ids
    )

    claim_text = (
        fixture_claim["claim_text"]
        .strip()
        .rstrip(".")
    )

    answer = f"{claim_text} {citations}."

    generation = {
        "question": case["description"],
        "answer": answer,
        "sources": sources,
        "source_count": len(sources),
        "status": "generated",
        "finish_reason": "stop",
        "provider": None,
        "model": None
    }

    mapping = map_claims_to_evidence(
        answer=answer,
        sources=sources
    )

    claims = mapping["claims"]

    require(
        len(claims) == 1,
        f"{case_id}: Expected exactly one mapped claim."
    )

    claim = claims[0]

    require(
        normalize_claim_text(claim["claim_text"])
        == normalize_claim_text(
            fixture_claim["claim_text"]
        ),
        f"{case_id}: Claim text changed during mapping."
    )

    require(
        claim["is_heading"] is False,
        f"{case_id}: Unexpected heading."
    )

    require(
        claim["association_status"] == "fully_mapped",
        f"{case_id}: Incomplete evidence mapping."
    )

    require(
        claim["has_evidence"] is True,
        f"{case_id}: Missing mapped evidence."
    )

    require(
        set(claim["valid_cited_ids"]) == set(source_ids),
        f"{case_id}: Citation mapping mismatch."
    )

    require(
        not claim["invalid_cited_ids"],
        f"{case_id}: Invalid citation identifiers."
    )

    require(
        claim["evidence_count"] == len(sources),
        f"{case_id}: Evidence count mismatch."
    )

    require(
        classify_deterministic_claim(claim) is None,
        f"{case_id}: Unexpected deterministic claim."
    )

    # Confirm that the real decision engine would
    # send this answer to semantic verification.

    preliminary = evaluate_verification_decision(
        generation_result=generation,
        grounding_result=None
    )

    require(
        preliminary["decision"] == "rejected"
        and preliminary["reasons"]
        == ["missing_grounding_report"],
        (
            f"{case_id}: Unexpected preliminary "
            f"decision: {preliminary['reasons']}"
        )
    )

    # The production mapper assigns C1 to each
    # independent answer. Preserve that identifier
    # locally and use the case ID for batched inference.

    batch_claim = deepcopy(claim)

    batch_claim["claim_id"] = case_id

    return {
        "case": deepcopy(case),
        "generation": generation,
        "original_claim": claim,
        "batch_claim": batch_claim
    }


# ==========================================================
# OFFLINE PREFLIGHT
# ==========================================================


def prepare_evaluation():

    print_section("EVALUATION PREFLIGHT")

    require(
        len(EVALUATION_CASES) == EXPECTED_CASE_COUNT,
        "Unexpected evaluation case count."
    )

    prepared = [
        prepare_evaluation_case(case)
        for case in EVALUATION_CASES
    ]

    batch_claims = [
        item["batch_claim"]
        for item in prepared
    ]

    claim_ids = [
        claim["claim_id"]
        for claim in batch_claims
    ]

    require(
        len(claim_ids) == len(set(claim_ids)),
        "Duplicate evaluation claim identifiers."
    )

    for item in prepared:

        print(
            f"[PASS] {item['case']['case_id']} | "
            f"Original claim: "
            f"{item['original_claim']['claim_id']} | "
            f"Batch claim: "
            f"{item['batch_claim']['claim_id']} | "
            f"Evidence: "
            f"{item['batch_claim']['valid_cited_ids']}"
        )

    batches = prepare_grounding_batches(
        claims=batch_claims,
        batch_size=BATCH_SIZE
    )

    require(
        len(batches) == 5,
        "Expected five grounding batches."
    )

    print("\nPrepared cases:", len(prepared))
    print("Prepared claims:", len(batch_claims))
    print("Prepared batches:", len(batches))
    print("Preliminary decisions: PASSED")
    print("Evidence mapping: PASSED")
    print("Document identity isolation: PASSED")
    print("External API requests so far: 0")

    return prepared, batch_claims


# ==========================================================
# RECONSTRUCT INDIVIDUAL GROUNDING REPORTS
# ==========================================================


def build_individual_report(
    prepared_case,
    assessment,
    batch_report
):

    original_claim = prepared_case["original_claim"]

    case_id = prepared_case["case"]["case_id"]

    original_id = original_claim["claim_id"]

    require(
        assessment["claim_id"] == case_id,
        f"{case_id}: Assessment identifier mismatch."
    )

    method = batch_report[
        "assessment_methods"
    ][case_id]

    require(
        method == "semantic",
        f"{case_id}: Unexpected assessment method."
    )

    individual_assessment = deepcopy(assessment)

    individual_assessment["claim_id"] = original_id

    # Revalidate the actual returned assessment
    # against the original production-mapped claim.

    validated = parse_grounding_response(
        response_text=json.dumps(
            {
                "assessments": [
                    individual_assessment
                ]
            },
            ensure_ascii=False,
            allow_nan=False
        ),
        claims=[original_claim]
    )

    status_counts = validated["status_counts"]

    metrics = calculate_grounding_metrics(
        status_counts
    )

    return {
        "verification_status": (
            batch_report["verification_status"]
        ),
        "verification_method": "semantic",
        "response_validation_passed": (
            validated["response_validation_passed"]
        ),
        "semantic_response_validation_passed": (
            batch_report[
                "semantic_response_validation_passed"
            ]
        ),
        "semantic_verification_performed": (
            batch_report[
                "semantic_verification_performed"
            ]
        ),
        "deterministic_verification_performed": False,
        "claim_count": 1,
        "semantic_claim_count": 1,
        "deterministic_claim_count": 0,
        "assessment_methods": {
            original_id: method
        },
        "assessments": validated["assessments"],
        "status_counts": status_counts,
        **metrics
    }


# ==========================================================
# COMPARE EXPECTED AND ACTUAL RESULTS
# ==========================================================


def evaluate_case(
    prepared_case,
    assessment,
    batch_report
):

    case = prepared_case["case"]

    individual_report = build_individual_report(
        prepared_case=prepared_case,
        assessment=assessment,
        batch_report=batch_report
    )

    decision = evaluate_verification_decision(
        generation_result=prepared_case["generation"],
        grounding_result=individual_report
    )

    actual_status = assessment["grounding_status"]

    actual_release = decision[
        "answer_release_allowed"
    ]

    expected_release = case["expected_release"]

    expected_support = case[
        "expected_supporting_ids"
    ]

    expected_contradiction = case[
        "expected_contradicting_ids"
    ]

    status_correct = (
        actual_status in case["expected_statuses"]
    )

    release_correct = (
        actual_release == expected_release
    )

    support_correct = (
        None
        if expected_support is None
        else set(expected_support)
        == set(assessment["supporting_source_ids"])
    )

    contradiction_correct = (
        None
        if expected_contradiction is None
        else set(expected_contradiction)
        == set(
            assessment["contradicting_source_ids"]
        )
    )

    passed = (
        status_correct
        and release_correct
        and support_correct is not False
        and contradiction_correct is not False
    )

    return {
        "case_id": case["case_id"],
        "description": case["description"],
        "claim_text": (
            prepared_case["original_claim"]["claim_text"]
        ),
        "expected_statuses": case["expected_statuses"],
        "actual_status": actual_status,
        "status_correct": status_correct,
        "expected_release": expected_release,
        "actual_release": actual_release,
        "release_correct": release_correct,
        "expected_supporting_ids": expected_support,
        "actual_supporting_ids": (
            assessment["supporting_source_ids"]
        ),
        "support_correct": support_correct,
        "expected_contradicting_ids": (
            expected_contradiction
        ),
        "actual_contradicting_ids": (
            assessment["contradicting_source_ids"]
        ),
        "contradiction_correct": (
            contradiction_correct
        ),
        "reasoning": assessment["reasoning"],
        "decision": decision["decision"],
        "decision_reasons": decision["reasons"],
        "grounding_coverage": (
            decision["grounding_coverage"]
        ),
        "passed": passed
    }


# ==========================================================
# SUMMARY METRICS
# ==========================================================


def print_summary(results, batch_report, elapsed):

    total = len(results)

    passed = sum(
        result["passed"]
        for result in results
    )

    status_correct = sum(
        result["status_correct"]
        for result in results
    )

    release_correct = sum(
        result["release_correct"]
        for result in results
    )

    true_acceptance = sum(
        result["expected_release"]
        and result["actual_release"]
        for result in results
    )

    true_rejection = sum(
        not result["expected_release"]
        and not result["actual_release"]
        for result in results
    )

    false_acceptance = sum(
        not result["expected_release"]
        and result["actual_release"]
        for result in results
    )

    false_rejection = sum(
        result["expected_release"]
        and not result["actual_release"]
        for result in results
    )

    expected_allowed = sum(
        result["expected_release"]
        for result in results
    )

    expected_blocked = total - expected_allowed

    support_checks = [
        result["support_correct"]
        for result in results
        if result["support_correct"] is not None
    ]

    contradiction_checks = [
        result["contradiction_correct"]
        for result in results
        if result["contradiction_correct"] is not None
    ]

    print_section("GROUNDING EVALUATION SUMMARY")

    print(f"Cases passed: {passed}/{total}")

    print(
        f"Allowed-status accuracy: "
        f"{status_correct}/{total} "
        f"({status_correct / total:.2%})"
    )

    print(
        f"Release decision accuracy: "
        f"{release_correct}/{total} "
        f"({release_correct / total:.2%})"
    )

    print("\nTrue acceptance:", true_acceptance)
    print("True rejection:", true_rejection)

    print(
        f"False acceptance: "
        f"{false_acceptance}/{expected_blocked}"
    )

    print(
        f"False rejection: "
        f"{false_rejection}/{expected_allowed}"
    )

    print(
        f"Supporting source accuracy: "
        f"{sum(support_checks)}/{len(support_checks)}"
    )

    print(
        f"Contradicting source accuracy: "
        f"{sum(contradiction_checks)}/"
        f"{len(contradiction_checks)}"
    )

    print(
        "\nSemantic requests:",
        batch_report["llm_request_count"]
    )

    print("Answer generation requests: 0")
    print("Database modifications: 0")

    print(
        "Token usage:",
        batch_report["usage"]
    )

    print(
        "Usage complete:",
        batch_report["usage_complete"]
    )

    print(
        "Semantic latency:",
        batch_report["semantic_latency_seconds"]
    )

    print(
        "Total elapsed seconds:",
        round(elapsed, 4)
    )

    failed_ids = [
        result["case_id"]
        for result in results
        if not result["passed"]
    ]

    print("\nFailed cases:", failed_ids)

    success = (
        total == EXPECTED_CASE_COUNT
        and passed == total
        and false_acceptance == 0
        and false_rejection == 0
        and batch_report["llm_request_count"] == 5
    )

    print(
        "Evaluation result:",
        "PASSED" if success else "FAILED"
    )

    return success



def run_paced_grounding(claims):

    original_generate = (
        grounding_verifier.generate_llm_response
    )

    request_count = 0
    last_request_started = None

    def paced_generate(*args, **kwargs):

        nonlocal request_count
        nonlocal last_request_started

        if last_request_started is not None:

            elapsed = (
                perf_counter()
                - last_request_started
            )

            wait_seconds = max(
                0.0,
                REQUEST_INTERVAL_SECONDS - elapsed
            )

            if wait_seconds > 0:

                print(
                    f"\n[PACE] Waiting "
                    f"{wait_seconds:.2f} seconds "
                    f"before the next request.",
                    flush=True
                )

                sleep(wait_seconds)

        request_count += 1

        print(
            f"\n[REQUEST {request_count}/5] "
            f"Starting semantic verification.",
            flush=True
        )

        last_request_started = perf_counter()

        result = original_generate(
            *args,
            **kwargs
        )

        print(
            f"[REQUEST {request_count}/5] "
            f"Completed successfully.",
            flush=True
        )

        return result

    with patch.object(
        grounding_verifier,
        "generate_llm_response",
        side_effect=paced_generate
    ):

        return verify_hybrid_grounding(
            claims=claims,
            batch_size=BATCH_SIZE
        )



# ==========================================================
# MAIN
# ==========================================================


def main():

    parser = argparse.ArgumentParser(
        description=(
            "Controlled VerityRAG grounding evaluation"
        )
    )

    modes = parser.add_mutually_exclusive_group(
        required=True
    )

    modes.add_argument(
        "--preflight",
        action="store_true"
    )

    modes.add_argument(
        "--live",
        action="store_true"
    )

    args = parser.parse_args()

    start_time = perf_counter()

    fixture_snapshot = deepcopy(
        EVALUATION_CASES
    )

    prepared, batch_claims = prepare_evaluation()

    require(
        EVALUATION_CASES == fixture_snapshot,
        "Evaluation fixtures were mutated."
    )

    if args.preflight:

        print_section("OFFLINE PREFLIGHT SUMMARY")

        print("Prepared cases: 20/20")
        print("Prepared batches: 5/5")
        print("Input mutation detected: False")
        print("External API requests: 0")
        print("Preflight result: PASSED")

        return 0

    print_section("LIVE SEMANTIC EVALUATION")

    print("Planned semantic requests: 5")
    print("Answer generation requests: 0")

    claim_snapshot = deepcopy(batch_claims)

    batch_report = run_paced_grounding(
        claims=batch_claims
    )

    require(
        batch_claims == claim_snapshot,
        "Grounding verifier mutated input claims."
    )

    require(
        batch_report["verification_status"]
        == "completed",
        "Grounding verification did not complete."
    )

    require(
        batch_report["response_validation_passed"]
        is True,
        "Grounding response validation failed."
    )

    require(
        batch_report[
            "semantic_response_validation_passed"
        ] is True,
        "Semantic response validation failed."
    )

    require(
        batch_report["semantic_verification_performed"]
        is True,
        "Semantic verification was not performed."
    )

    require(
        batch_report["semantic_claim_count"]
        == EXPECTED_CASE_COUNT,
        "Semantic claim count mismatch."
    )

    assessments = batch_report["assessments"]

    expected_ids = [
        claim["claim_id"]
        for claim in batch_claims
    ]

    actual_ids = [
        assessment["claim_id"]
        for assessment in assessments
    ]

    require(
        actual_ids == expected_ids,
        "Assessment coverage or ordering mismatch."
    )

    results = []

    for item, assessment in zip(
        prepared,
        assessments
    ):

        result = evaluate_case(
            prepared_case=item,
            assessment=assessment,
            batch_report=batch_report
        )

        results.append(result)

        print_section(
            f"{result['case_id']} | "
            f"{result['description']}"
        )

        print(
            json.dumps(
                result,
                indent=4,
                ensure_ascii=False
            )
        )

    require(
        EVALUATION_CASES == fixture_snapshot,
        "Evaluation fixtures were mutated."
    )

    success = print_summary(
        results=results,
        batch_report=batch_report,
        elapsed=perf_counter() - start_time
    )

    return 0 if success else 1


if __name__ == "__main__":

    raise SystemExit(main())
