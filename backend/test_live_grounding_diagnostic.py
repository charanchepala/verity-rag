
import json
from copy import deepcopy

from app.database import SessionLocal

from app.retrieval.benchmark import (
    UPGRADED_BENCHMARK_DOCUMENT_ID,
)

from app.retrieval.hybrid_search import hybrid_search

from app.generation.answer_generator import generate_answer

from app.generation.claim_evidence_mapper import (
    map_claims_to_evidence,
)

from app.generation.verification_service import (
    verify_generated_answer,
)

from app.rag.pipeline import (
    enforce_release_policy,
    select_released_sources,
    calculate_total_usage,
    resolve_pipeline_status,
)


DOCUMENT_ID = UPGRADED_BENCHMARK_DOCUMENT_ID

QUESTION = (
    "What is the difference between "
    "authentication and authorization?"
)

TOP_K = 3

REQUIRED_INDICES = {6, 7}


def print_section(title, data):

    print("\n" + "=" * 80)
    print(title)
    print("=" * 80)

    print(
        json.dumps(
            data,
            indent=4,
            ensure_ascii=False,
            default=str,
        )
    )


def main():

    print("=" * 80)
    print("VERITYRAG - LIVE GROUNDING DIAGNOSTIC")
    print("=" * 80)

    print("\nDEVELOPMENT ONLY")
    print("Synthetic benchmark document only.")
    print("Do not expose this output through public APIs.")

    print("\nQuestion:", QUESTION)
    print("Document:", DOCUMENT_ID)
    print("Top K:", TOP_K)

    # ==================================================
    # STAGE 1: RETRIEVAL
    # ==================================================

    with SessionLocal() as db:

        retrieved_chunks = hybrid_search(
            db=db,
            question=QUESTION,
            document_id=DOCUMENT_ID,
            top_k=TOP_K,
        )

    print_section(
        "STAGE 1 - RETRIEVED CHUNKS",
        retrieved_chunks,
    )

    retrieved_indices = {
        chunk["chunk_index"]
        for chunk in retrieved_chunks
    }

    if not REQUIRED_INDICES.issubset(retrieved_indices):

        print("\nRETRIEVAL PREFLIGHT FAILED")

        print(
            "Missing required chunks:",
            sorted(REQUIRED_INDICES - retrieved_indices),
        )

        print("External LLM requests: 0")

        return 1

    if any(
        str(chunk["document_id"]) != DOCUMENT_ID
        for chunk in retrieved_chunks
    ):

        print("Document isolation violation.")
        print("External LLM requests: 0")

        return 1

    print("\nRetrieval preflight: PASSED")

    # ==================================================
    # STAGE 2: GENERATION
    # ==================================================

    generation_result = generate_answer(
        question=QUESTION,
        retrieved_chunks=retrieved_chunks,
    )

    generation_snapshot = deepcopy(
        generation_result
    )

    print_section(
        "STAGE 2 - RAW GENERATION RESULT",
        generation_snapshot,
    )

    print_section(
        "STAGE 2A - SOURCE IDENTIFIER MAPPING",
        [
            {
                "source_id": source["source_id"],
                "chunk_index": source["chunk_index"],
                "page_number": source["page_number"],
                "page_end": source.get("page_end"),
            }
            for source in generation_snapshot["sources"]
        ],
    )

    # ==================================================
    # STAGE 3: CLAIM AND EVIDENCE MAPPING
    # ==================================================

    claim_mapping = map_claims_to_evidence(
        answer=generation_snapshot["answer"],
        sources=generation_snapshot["sources"],
    )

    print_section(
        "STAGE 3 - CLAIM TO EVIDENCE MAPPING",
        claim_mapping,
    )

    # ==================================================
    # STAGE 4: VERIFICATION
    # ==================================================

    verification_result = verify_generated_answer(
        generation_result=deepcopy(
            generation_snapshot
        ),
    )

    print_section(
        "STAGE 4 - INTERNAL VERIFICATION RESULT",
        verification_result,
    )

    grounding_report = verification_result.get(
        "grounding_report"
    )

    assessments = []

    if isinstance(grounding_report, dict):

        assessments = grounding_report.get(
            "assessments",
            [],
        )

    print_section(
        "STAGE 4A - GROUNDING ASSESSMENTS",
        assessments,
    )

    # ==================================================
    # STAGE 5: CLAIM LEVEL DIAGNOSTIC
    # ==================================================

    assessment_lookup = {
        assessment["claim_id"]: assessment
        for assessment in assessments
    }

    claim_diagnostics = []

    for claim in claim_mapping.get("claims", []):

        claim_id = claim["claim_id"]

        assessment = assessment_lookup.get(
            claim_id,
            {},
        )

        claim_diagnostics.append({
            "claim_id": claim_id,

            "claim_text":
                claim.get("claim_text"),

            "cited_ids":
                claim.get("cited_ids"),

            "valid_cited_ids":
                claim.get("valid_cited_ids"),

            "invalid_cited_ids":
                claim.get("invalid_cited_ids"),

            "association_status":
                claim.get("association_status"),

            "evidence":
                claim.get("evidence", []),

            "grounding_status":
                assessment.get("grounding_status"),

            "reasoning":
                assessment.get("reasoning"),

            "supporting_source_ids":
                assessment.get("supporting_source_ids"),

            "contradicting_source_ids":
                assessment.get("contradicting_source_ids"),
        })

    print_section(
        "STAGE 5 - CLAIM LEVEL DIAGNOSTIC",
        claim_diagnostics,
    )

    print_section(
        "STAGE 5A - BLOCKED CLAIMS",
        verification_result.get(
            "blocked_claims",
            [],
        ),
    )

    # ==================================================
    # STAGE 6: RELEASE POLICY
    # ==================================================

    release_result = enforce_release_policy(
        generation_result=generation_snapshot,
        verification_result=verification_result,
    )

    released_sources = select_released_sources(
        sources=generation_snapshot["sources"],
        verification_result=release_result,
    )

    final_status = resolve_pipeline_status(
        release_result
    )

    total_usage = calculate_total_usage(
        generation_result=generation_snapshot,
        verification_result=release_result,
    )

    print_section(
        "STAGE 6 - RELEASE POLICY RESULT",
        {
            "pipeline_status": final_status,

            "execution_status":
                release_result.get("execution_status"),

            "decision":
                release_result.get("decision"),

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

            "failure_stage":
                release_result.get("failure_stage"),

            "released_sources": released_sources,

            "released_source_count":
                len(released_sources),

            "total_usage": total_usage,
        },
    )

    # ==================================================
    # FINAL SUMMARY
    # ==================================================

    print("\n" + "=" * 80)
    print("DIAGNOSTIC SUMMARY")
    print("=" * 80)

    print("Retrieved indices:", sorted(retrieved_indices))

    print(
        "Generation status:",
        generation_snapshot.get("status"),
    )

    print(
        "Verification execution:",
        verification_result.get("execution_status"),
    )

    print(
        "Verification decision:",
        verification_result.get("decision"),
    )

    print(
        "Grounding coverage:",
        verification_result.get("grounding_coverage"),
    )

    print(
        "Release allowed:",
        release_result.get("answer_release_allowed"),
    )

    print("Released sources:", len(released_sources))

    print("Final pipeline status:", final_status)

    print(
        "Total tokens:",
        total_usage.get("total_tokens"),
    )

    print("\nDiagnostic execution completed.")
    print("Manual root cause assessment: REQUIRED")

    return 0


if __name__ == "__main__":

    raise SystemExit(main())
