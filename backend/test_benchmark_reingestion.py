
from pathlib import Path
from hashlib import sha256

from sqlalchemy import text

from app.database import SessionLocal
from app.ingestion.chunker import count_tokens


OLD_DOCUMENT_ID = (
    "406484ef-5a50-4e7f-996c-857b7a90f9e7"
)

NEW_DOCUMENT_ID = (
    "a031449b-1253-4d31-bb03-0c1079c2a583"
)

ORIGINAL_PDF = Path(
    "test_data/verity_knowledge_base.pdf"
)

STORED_PDF = Path(
    "uploads/15d137ac-6612-47be-863c-487e4969343a.pdf"
)

EXPECTED_INVENTORY = [
    (0, 1, 1, 140),
    (1, 2, 2, 428),
    (2, 2, 2, 277),
    (3, 3, 3, 423),
    (4, 3, 3, 277),
    (5, 4, 4, 482),
    (6, 4, 4, 235),
    (7, 4, 5, 11),
    (8, 5, 5, 422),
    (9, 5, 5, 237),
    (10, 5, 6, 10),
    (11, 6, 6, 396),
    (12, 6, 6, 204),
]

EXPECTED_CROSS_PAGE_CONTENT = {
    7: (
        "Authorization determines what an "
        "authenticated identity is allowed to do."
    ),
    10: (
        "The training set is used to fit "
        "model parameters."
    ),
}


def get_file_hash(path):

    return sha256(path.read_bytes()).hexdigest()


def get_chunks(db, document_id):

    return db.execute(
        text("""
            SELECT
                id,
                document_id,
                chunk_index,
                page_number,
                page_end,
                content,
                embedding IS NOT NULL
                    AS has_embedding,
                vector_dims(embedding)
                    AS embedding_dimensions,
                search_vector IS NOT NULL
                    AS has_search_vector,
                LENGTH(search_vector::text)
                    AS search_vector_length
            FROM document_chunks
            WHERE document_id = :document_id
            ORDER BY chunk_index
        """),
        {"document_id": document_id},
    ).mappings().all()


def main():

    checks = []

    def check(name, condition):

        passed = bool(condition)

        checks.append((name, passed))

        print(
            f"[{'PASS' if passed else 'FAIL'}] "
            f"{name}"
        )

    db = SessionLocal()

    try:

        print("=" * 75)
        print("VERITYRAG - BENCHMARK RE-INGESTION")
        print("=" * 75)

        # SECTION 1: Database inventory

        total_documents = db.execute(
            text("SELECT COUNT(*) FROM documents")
        ).scalar_one()

        total_chunks = db.execute(
            text("SELECT COUNT(*) FROM document_chunks")
        ).scalar_one()

        old_chunks = get_chunks(
            db, OLD_DOCUMENT_ID
        )

        new_chunks = get_chunks(
            db, NEW_DOCUMENT_ID
        )

        new_document = db.execute(
            text("""
                SELECT id, filename, status
                FROM documents
                WHERE id = :document_id
            """),
            {"document_id": NEW_DOCUMENT_ID},
        ).mappings().one_or_none()

        print("\nDATABASE INVENTORY")
        print("-" * 75)

        print("Total documents:", total_documents)
        print("Total chunks:", total_chunks)
        print("Old benchmark chunks:", len(old_chunks))
        print("New benchmark chunks:", len(new_chunks))

        check(
            "Total documents equal 6",
            total_documents == 6,
        )

        check(
            "Total database chunks equal 30",
            total_chunks == 30,
        )

        check(
            "New benchmark document exists",
            new_document is not None,
        )

        check(
            "New document filename is correct",
            new_document is not None
            and new_document["filename"]
            == ORIGINAL_PDF.name,
        )

        check(
            "New document status is uploaded",
            new_document is not None
            and new_document["status"] == "uploaded",
        )

        check(
            "Old benchmark retains 11 chunks",
            len(old_chunks) == 11,
        )

        check(
            "Old benchmark remains single-page",
            bool(old_chunks)
            and all(
                c["page_number"] == c["page_end"]
                for c in old_chunks
            ),
        )

        check(
            "New benchmark contains 13 chunks",
            len(new_chunks) == 13,
        )

        # SECTION 2: Stored PDF integrity

        print("\nPDF INTEGRITY")
        print("-" * 75)

        check(
            "Original PDF exists",
            ORIGINAL_PDF.is_file(),
        )

        check(
            "New stored PDF exists",
            STORED_PDF.is_file(),
        )

        hashes_match = (
            ORIGINAL_PDF.is_file()
            and STORED_PDF.is_file()
            and get_file_hash(ORIGINAL_PDF)
            == get_file_hash(STORED_PDF)
        )

        check(
            "Original and stored PDF hashes match",
            hashes_match,
        )

        # SECTION 3: Chunk inventory

        print("\nNEW CHUNK INVENTORY")
        print("-" * 75)

        actual_inventory = []

        for chunk in new_chunks:

            tokens = count_tokens(
                chunk["content"]
            )

            actual_inventory.append(
                (
                    chunk["chunk_index"],
                    chunk["page_number"],
                    chunk["page_end"],
                    tokens,
                )
            )

            print(
                f"Chunk {chunk['chunk_index']:02d} | "
                f"Pages {chunk['page_number']}-"
                f"{chunk['page_end']} | "
                f"Tokens: {tokens:3d} | "
                f"Embedding: "
                f"{chunk['embedding_dimensions']}"
            )

        check(
            "Exact expected chunk inventory",
            actual_inventory == EXPECTED_INVENTORY,
        )

        check(
            "Sequential chunk indices",
            [
                c["chunk_index"]
                for c in new_chunks
            ] == list(range(13)),
        )

        check(
            "All chunk identifiers are unique",
            len({
                c["id"] for c in new_chunks
            }) == 13,
        )

        check(
            "All chunks belong to new document",
            bool(new_chunks)
            and all(
                str(c["document_id"])
                == NEW_DOCUMENT_ID
                for c in new_chunks
            ),
        )

        check(
            "Old and new chunk IDs are disjoint",
            bool(old_chunks)
            and bool(new_chunks)
            and not (
                {c["id"] for c in old_chunks}
                & {c["id"] for c in new_chunks}
            ),
        )

        check(
            "All chunks contain nonempty content",
            bool(new_chunks)
            and all(
                c["content"].strip()
                for c in new_chunks
            ),
        )

        check(
            "All chunks respect 500-token limit",
            bool(new_chunks)
            and all(
                0 < row[3] <= 500
                for row in actual_inventory
            ),
        )

        check(
            "All page ranges are valid",
            bool(new_chunks)
            and all(
                1 <= c["page_number"]
                <= c["page_end"] <= 6
                for c in new_chunks
            ),
        )

        # SECTION 4: Cross-page reconstruction

        print("\nCROSS-PAGE CONTENT")
        print("-" * 75)

        cross_page_chunks = [
            c for c in new_chunks
            if c["page_end"] > c["page_number"]
        ]

        single_page_chunks = [
            c for c in new_chunks
            if c["page_end"] == c["page_number"]
        ]

        check(
            "Exactly 11 single-page chunks",
            len(single_page_chunks) == 11,
        )

        check(
            "Exactly 2 cross-page chunks",
            len(cross_page_chunks) == 2,
        )

        check(
            "Cross-page indices are 7 and 10",
            [
                c["chunk_index"]
                for c in cross_page_chunks
            ] == [7, 10],
        )

        for chunk in cross_page_chunks:

            print(
                f"\nChunk {chunk['chunk_index']} | "
                f"Pages {chunk['page_number']}-"
                f"{chunk['page_end']}"
            )

            print(chunk["content"])

        actual_cross_page_content = {
            c["chunk_index"]: c["content"]
            for c in cross_page_chunks
        }

        check(
            "Exact reconstructed sentences preserved",
            actual_cross_page_content
            == EXPECTED_CROSS_PAGE_CONTENT,
        )

        check(
            "Exact cross-page ranges preserved",
            [
                (
                    c["page_number"],
                    c["page_end"],
                )
                for c in cross_page_chunks
            ] == [(4, 5), (5, 6)],
        )

        # SECTION 5: Embeddings and full-text search

        print("\nEMBEDDINGS AND SEARCH VECTORS")
        print("-" * 75)

        check(
            "All 13 chunks have embeddings",
            len(new_chunks) == 13
            and all(
                c["has_embedding"]
                for c in new_chunks
            ),
        )

        check(
            "All embeddings have 384 dimensions",
            bool(new_chunks)
            and all(
                c["embedding_dimensions"] == 384
                for c in new_chunks
            ),
        )

        check(
            "All 13 chunks have search vectors",
            len(new_chunks) == 13
            and all(
                c["has_search_vector"]
                for c in new_chunks
            ),
        )

        check(
            "All search vectors are nonempty",
            bool(new_chunks)
            and all(
                (c["search_vector_length"] or 0) > 0
                for c in new_chunks
            ),
        )

        check(
            "Cross-page chunks have embeddings",
            len(cross_page_chunks) == 2
            and all(
                c["has_embedding"]
                and c["embedding_dimensions"] == 384
                for c in cross_page_chunks
            ),
        )

        check(
            "Cross-page chunks have search vectors",
            len(cross_page_chunks) == 2
            and all(
                c["has_search_vector"]
                and (c["search_vector_length"] or 0) > 0
                for c in cross_page_chunks
            ),
        )

        # SECTION 6: Summary

        passed = sum(
            result for _, result in checks
        )

        failed = len(checks) - passed

        print("\n" + "=" * 75)
        print("BENCHMARK RE-INGESTION SUMMARY")
        print("=" * 75)

        print("Old document ID:", OLD_DOCUMENT_ID)
        print("New document ID:", NEW_DOCUMENT_ID)

        print("Checks executed:", len(checks))
        print(f"Checks passed: {passed}/{len(checks)}")
        print("Checks failed:", failed)

        print("External LLM requests: 0")
        print("Database modifications: 0")

        if failed:

            print("\nFAILED CHECKS:")

            for name, result in checks:

                if not result:
                    print("-", name)

        print(
            "\nFinal result:",
            "PASSED" if failed == 0 else "FAILED",
        )

        return 0 if failed == 0 else 1

    finally:

        db.close()


if __name__ == "__main__":

    raise SystemExit(main())
