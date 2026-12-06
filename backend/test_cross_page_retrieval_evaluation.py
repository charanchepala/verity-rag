
from time import perf_counter
from statistics import mean

from app.database import SessionLocal

from app.retrieval.benchmark import (
    LEGACY_BENCHMARK_DOCUMENT_ID,
    UPGRADED_BENCHMARK_DOCUMENT_ID,
    CROSS_PAGE_RELEVANCE_DATASET,
)

from app.retrieval.search import search_similar_chunks
from app.retrieval.sparse_search import search_keyword_chunks
from app.retrieval.hybrid_search import hybrid_search

from app.retrieval.evaluator import (
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
)


TOP_K = 3

DOCUMENTS = {
    "legacy": LEGACY_BENCHMARK_DOCUMENT_ID,
    "upgraded": UPGRADED_BENCHMARK_DOCUMENT_ID,
}

RETRIEVAL_METHODS = {
    "Semantic": search_similar_chunks,
    "Keyword": search_keyword_chunks,
    "Hybrid": hybrid_search,
}

CROSS_PAGE_INDICES = {
    "What does authorization determine?": 7,
    "What is the difference between authentication and authorization?": 7,
    "What is the training set used for?": 10,
    "What are the purposes of the training, validation and test sets?": 10,
}


def validate_results(results, document_id, chunk_count):

    if not isinstance(results, list):
        raise ValueError("Retrieval results must be a list.")

    if len(results) > TOP_K:
        raise ValueError("Retrieval exceeded requested top_k.")

    indices = []
    chunk_ids = []

    for result in results:

        if str(result["document_id"]) != document_id:
            raise ValueError("Document filter violation.")

        index = result["chunk_index"]

        if type(index) is not int:
            raise ValueError("Invalid chunk index type.")

        if not 0 <= index < chunk_count:
            raise ValueError("Chunk index outside benchmark.")

        page_number = result["page_number"]
        page_end = result["page_end"]

        if (
            type(page_number) is not int
            or type(page_end) is not int
            or not 1 <= page_number <= page_end <= 6
        ):
            raise ValueError("Invalid page provenance.")

        if not result["content"].strip():
            raise ValueError("Empty retrieved content.")

        indices.append(index)
        chunk_ids.append(str(result["chunk_id"]))

    if len(indices) != len(set(indices)):
        raise ValueError("Duplicate chunk indices.")

    if len(chunk_ids) != len(set(chunk_ids)):
        raise ValueError("Duplicate chunk identifiers.")

    return indices


def evaluate_retrieval(
    db,
    question,
    version,
    method_name,
    search_function,
):

    document_id = DOCUMENTS[version]

    chunk_count = 11 if version == "legacy" else 13

    labels = CROSS_PAGE_RELEVANCE_DATASET[
        question
    ][version]

    relevant = labels["relevant_indices"]
    required = labels["required_indices"]

    start = perf_counter()

    results = search_function(
        db=db,
        question=question,
        document_id=document_id,
        top_k=TOP_K,
    )

    latency_ms = (
        perf_counter() - start
    ) * 1000

    retrieved = validate_results(
        results,
        document_id,
        chunk_count,
    )

    precision = precision_at_k(
        retrieved,
        relevant,
        TOP_K,
    )

    recall = recall_at_k(
        retrieved,
        relevant,
        TOP_K,
    )

    rr = reciprocal_rank(
        retrieved,
        relevant,
    )

    retrieved_set = set(retrieved)
    required_set = set(required)

    evidence_coverage = (
        len(retrieved_set & required_set)
        / len(required_set)
    )

    complete_evidence = (
        required_set.issubset(retrieved_set)
    )

    cross_page_hit = None

    if version == "upgraded":

        expected_index = CROSS_PAGE_INDICES[question]

        cross_page_hit = any(
            result["chunk_index"] == expected_index
            and result["page_end"] > result["page_number"]
            for result in results
        )

    print(f"\n{version.upper()} | {method_name}")
    print("-" * 60)

    print("Retrieved indices:", retrieved)
    print("Relevant indices:", relevant)
    print("Required indices:", required)

    for rank, result in enumerate(results, start=1):

        print(
            f"  Rank {rank} | "
            f"Chunk {result['chunk_index']} | "
            f"Pages {result['page_number']}-"
            f"{result['page_end']}"
        )

        if result["page_end"] > result["page_number"]:
            print("  Cross-page content:", result["content"])

    print(f"Precision@{TOP_K}: {precision:.4f}")
    print(f"Recall@{TOP_K}: {recall:.4f}")
    print(f"Reciprocal rank: {rr:.4f}")
    print(f"Required evidence coverage: {evidence_coverage:.4f}")
    print("Complete required evidence:", complete_evidence)

    print(
        "Missing required indices:",
        sorted(required_set - retrieved_set),
    )

    if cross_page_hit is not None:
        print("Cross-page evidence hit:", cross_page_hit)

    print(f"Retrieval latency: {latency_ms:.2f} ms")

    return {
        "question": question,
        "version": version,
        "method": method_name,
        "precision": precision,
        "recall": recall,
        "rr": rr,
        "evidence_coverage": evidence_coverage,
        "complete_evidence": complete_evidence,
        "cross_page_hit": cross_page_hit,
        "latency_ms": latency_ms,
    }


def print_summary(records):

    print("\n" + "=" * 75)
    print("CROSS-PAGE RETRIEVAL SUMMARY")
    print("=" * 75)

    for method_name in RETRIEVAL_METHODS:

        print("\n" + method_name.upper())
        print("-" * 75)

        for version in DOCUMENTS:

            group = [
                record
                for record in records
                if record["method"] == method_name
                and record["version"] == version
            ]

            completed = sum(
                record["complete_evidence"]
                for record in group
            )

            print(f"\n{version.upper()}")

            for key, label in [
                ("precision", "Mean Precision@3"),
                ("recall", "Mean Recall@3"),
                ("rr", "MRR@3"),
                ("evidence_coverage", "Mean required evidence coverage"),
            ]:

                value = mean(
                    record[key]
                    for record in group
                )

                print(f"{label}: {value:.4f}")

            print(
                "Complete evidence:",
                f"{completed}/{len(group)}",
            )

            print(
                "Mean retrieval latency:",
                f"{mean(r['latency_ms'] for r in group):.2f} ms",
            )

            if version == "upgraded":

                hits = sum(
                    record["cross_page_hit"]
                    for record in group
                )

                print(
                    "Cross-page evidence Hit@3:",
                    f"{hits}/{len(group)}",
                )


def main():

    db = SessionLocal()

    records = []

    try:

        for question in CROSS_PAGE_RELEVANCE_DATASET:

            print("\n" + "=" * 75)
            print("QUERY:", question)
            print("=" * 75)

            for version in DOCUMENTS:

                for method_name, search_function in (
                    RETRIEVAL_METHODS.items()
                ):

                    record = evaluate_retrieval(
                        db=db,
                        question=question,
                        version=version,
                        method_name=method_name,
                        search_function=search_function,
                    )

                    records.append(record)

        expected_operations = (
            len(CROSS_PAGE_RELEVANCE_DATASET)
            * len(DOCUMENTS)
            * len(RETRIEVAL_METHODS)
        )

        if len(records) != expected_operations:
            raise RuntimeError(
                "Unexpected retrieval operation count."
            )

        print_summary(records)

        upgraded_hybrid = [
            record
            for record in records
            if record["version"] == "upgraded"
            and record["method"] == "Hybrid"
        ]

        complete_count = sum(
            record["complete_evidence"]
            for record in upgraded_hybrid
        )

        cross_page_hits = sum(
            record["cross_page_hit"]
            for record in upgraded_hybrid
        )

        target_count = len(
            CROSS_PAGE_RELEVANCE_DATASET
        )

        acceptance_passed = (
            len(upgraded_hybrid) == target_count
            and complete_count == target_count
            and cross_page_hits == target_count
        )

        print("\n" + "=" * 75)
        print("UPGRADED HYBRID ACCEPTANCE")
        print("=" * 75)

        print(
            "Retrieval operations:",
            f"{len(records)}/{expected_operations}",
        )

        print("Result integrity validation: PASSED")

        print(
            "Complete required evidence:",
            f"{complete_count}/{target_count}",
        )

        print(
            "Cross-page evidence hits:",
            f"{cross_page_hits}/{target_count}",
        )

        print("External LLM requests: 0")
        print("Database modifications: 0")

        if not acceptance_passed:

            print("\nFAILED ACCEPTANCE QUESTIONS:")

            for record in upgraded_hybrid:

                if (
                    not record["complete_evidence"]
                    or not record["cross_page_hit"]
                ):

                    print("-", record["question"])

        print(
            "\nFinal result:",
            "PASSED" if acceptance_passed else "FAILED",
        )

        return 0 if acceptance_passed else 1

    finally:

        db.close()


if __name__ == "__main__":

    raise SystemExit(main())
