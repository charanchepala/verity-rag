
from app.database import SessionLocal
from app.retrieval.hybrid_search import hybrid_search


from app.retrieval.benchmark import (
    UPGRADED_BENCHMARK_DOCUMENT_ID,
)


DOCUMENT_ID = UPGRADED_BENCHMARK_DOCUMENT_ID

TOP_K = 3

TEST_CASES = [
    {
        "id": "L02",
        "question": (
            "What is the difference between "
            "authentication and authorization?"
        )
    },
    {
        "id": "L03",
        "question": (
            "What are confidentiality, integrity, "
            "and availability in cybersecurity?"
        )
    },
    {
        "id": "L04",
        "question": (
            "What are the differences between "
            "IaaS, PaaS, and SaaS?"
        )
    },
    {
        "id": "L05",
        "question": (
            "How do PostgreSQL transactions and "
            "backups serve different purposes?"
        )
    }
]


def main():
    print("=" * 80)
    print("VERITYRAG - LIVE RETRIEVAL PREFLIGHT")
    print("=" * 80)

    completed = 0

    with SessionLocal() as db:
        for case in TEST_CASES:
            print("\n" + "=" * 80)
            print(f"TEST: {case['id']}")
            print(f"QUESTION: {case['question']}")
            print("=" * 80)

            chunks = hybrid_search(
                db=db,
                question=case["question"],
                document_id=DOCUMENT_ID,
                top_k=TOP_K
            )

            assert isinstance(chunks, list)

            assert 1 <= len(chunks) <= TOP_K, (
                "Unexpected retrieval result count."
            )

            seen_ids = set()
            seen_indices = set()

            for chunk in chunks:

                assert chunk["document_id"] == DOCUMENT_ID

                assert isinstance(chunk["chunk_id"], str)
                assert chunk["chunk_id"]

                assert chunk["chunk_id"] not in seen_ids
                seen_ids.add(chunk["chunk_id"])

                assert type(chunk["chunk_index"]) is int
                assert 0 <= chunk["chunk_index"] < 13

                assert chunk["chunk_index"] not in seen_indices
                seen_indices.add(chunk["chunk_index"])

                assert type(chunk["page_number"]) is int
                assert type(chunk["page_end"]) is int

                assert (
                    1
                    <= chunk["page_number"]
                    <= chunk["page_end"]
                    <= 6
                )

                assert isinstance(chunk["content"], str)
                assert chunk["content"].strip()

            print("Retrieval integrity: PASSED")
            print(f"Retrieved chunks: {len(chunks)}")

            for rank, chunk in enumerate(chunks, start=1):
                print("\n" + "-" * 80)

                print(f"Rank: {rank}")
                print(f"Pages: {chunk['page_number']}-{chunk['page_end']}")
                print(f"Chunk index: {chunk['chunk_index']}")
                print(f"RRF score: {chunk.get('rrf_score')}")

                print("\nCONTENT:")
                print(chunk["content"])

            if not chunks:
                print("\nResult: FAILED - No chunks retrieved.")
                raise SystemExit(1)

            completed += 1

    print("\n" + "=" * 80)
    print("PREFLIGHT SUMMARY")
    print("=" * 80)

    print(
        f"Retrieval executions completed: "
        f"{completed}/{len(TEST_CASES)}"
    )

    print("Generation API requests: 0")
    print("Grounding API requests: 0")
    print("Retrieval integrity validation: PASSED")
    print("Manual evidence assessment: PENDING")
    print("Final execution result: PASSED")


if __name__ == "__main__":
    main()
