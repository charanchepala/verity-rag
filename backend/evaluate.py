"""Evaluate the upgraded benchmark PDF with optional live generation."""

import argparse
from hashlib import file_digest
import json
from pathlib import Path
from statistics import mean
from time import perf_counter, sleep
from uuid import UUID

from sqlalchemy import select

from app.database import SessionLocal
from app.models import Document, DocumentChunk
from app.models.evaluation_result import BenchmarkRun
from app.rag.pipeline import run_rag_pipeline
from app.retrieval.benchmark import BENCHMARK_DOCUMENT_ID, CROSS_PAGE_RELEVANCE_DATASET
from app.retrieval.evaluator import precision_at_k, recall_at_k, reciprocal_rank
from app.retrieval.hybrid_search import hybrid_search

SUPPORTED_CASES = {
    "What does authorization determine?": ("authenticated", "allowed"),
    "What is the training set used for?": ("train", "model"),
}
NEGATIVE_CASE = "What is the serial number of the rover's laser altimeter?"
SAMPLE_PDF = Path(__file__).with_name("test_data") / "verity_knowledge_base.pdf"


def validate_corpus(db, document_id):
    document = db.get(Document, document_id)
    if document is None or document.deleted_at is not None:
        raise ValueError("Benchmark document is unavailable.")
    if str(document_id) == BENCHMARK_DOCUMENT_ID:
        return
    with Path(document.file_path).open("rb") as uploaded, SAMPLE_PDF.open("rb") as sample:
        if file_digest(uploaded, "sha256").digest() != file_digest(sample, "sha256").digest():
            raise ValueError("Benchmark judgments apply to the sample knowledge base.")


def evaluate(document_id, top_k, live=False, interval=65):
    with SessionLocal() as db:
        validate_corpus(db, document_id)
        indices = set(db.scalars(select(DocumentChunk.chunk_index).where(
            DocumentChunk.document_id == document_id,
            DocumentChunk.embedding.is_not(None),
        )))
    expected_indices = {
        index
        for case in CROSS_PAGE_RELEVANCE_DATASET.values()
        for index in case["upgraded"]["relevant_indices"]
    }
    if not expected_indices <= indices:
        raise ValueError("The benchmark document is missing its expected embedded chunks.")

    retrieval = []
    for question, case in CROSS_PAGE_RELEVANCE_DATASET.items():
        judgment = case["upgraded"]
        start = perf_counter()
        with SessionLocal() as db:
            hits = hybrid_search(db, question, str(document_id), top_k)
        elapsed = perf_counter() - start
        retrieved = [hit["chunk_index"] for hit in hits]
        relevant = judgment["relevant_indices"]
        retrieval.append({
            "question": question,
            "retrieved_chunk_indices": retrieved,
            "precision": precision_at_k(retrieved, relevant, top_k),
            "recall": recall_at_k(retrieved, relevant, top_k),
            "reciprocal_rank": reciprocal_rank(retrieved, relevant),
            "required_evidence_retrieved": set(judgment["required_indices"]) <= set(retrieved),
            "seconds": elapsed,
        })

    generation = []
    if live:
        for question, terms in [*SUPPORTED_CASES.items(), (NEGATIVE_CASE, ())]:
            if generation:
                sleep(interval)
            with SessionLocal() as db:
                result = run_rag_pipeline(
                    db, question, str(document_id), top_k, release_read_transaction=True,
                )
            status = result["status"]
            verified = status == "verified"
            expected_evidence = CROSS_PAGE_RELEVANCE_DATASET.get(question, {}).get("upgraded", {})
            cited = {source["chunk_index"] for source in result["sources"]}
            if terms:
                passed = (
                    verified
                    and all(term in result["answer"].casefold() for term in terms)
                    and set(expected_evidence["required_indices"]) <= cited
                )
            else:
                passed = status in {"insufficient_context", "verification_rejected"} and not cited
            generation.append({
                "question": question,
                "status": status,
                "passed": passed,
                "cited_chunk_indices": sorted(cited),
                "total_usage": result["total_usage"],
                "seconds": result["latency"]["total_seconds"],
            })
            if status == "verification_failed":
                break

    return {
        "document_id": str(document_id),
        "top_k": top_k,
        "retrieval": retrieval,
        "retrieval_means": {
            field: mean(row[field] for row in retrieval)
            for field in ("precision", "recall", "reciprocal_rank", "required_evidence_retrieved", "seconds")
        },
        "generation": generation,
        "generation_complete": len(generation) == len(SUPPORTED_CASES) + 1,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--document-id", type=UUID, default=UUID(BENCHMARK_DOCUMENT_ID))
    parser.add_argument("--top-k", type=int, choices=range(1, 6), default=3)
    parser.add_argument("--live", action="store_true", help="Opt in to Groq requests.")
    parser.add_argument("--save", action="store_true", help="Save measured results to the document owner's dashboard.")
    args = parser.parse_args()
    try:
        report = evaluate(args.document_id, args.top_k, args.live)
        if args.save:
            with SessionLocal.begin() as db:
                db.add(BenchmarkRun(document_id=args.document_id, report=report))
    except Exception as error:
        parser.exit(2, f"Evaluation stopped ({type(error).__name__}). Check the database and provider configuration.\n")
    print(json.dumps(report, indent=2))
    if args.live and (
        not report["generation_complete"] or not all(row["passed"] for row in report["generation"])
    ):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
