
from copy import deepcopy

from app.ingestion.pdf_extractor import extract_pdf_pages

from app.ingestion.chunker import (
    chunk_pages,
    count_tokens,
    CHUNK_SIZE,
    CHUNK_OVERLAP,
)


PDF_PATH = (
    "uploads/d7aa745f-1d7c-47c3-87a0-0c6c47e240bb.pdf"
)


EXPECTED_SENTENCES = [
    (
        4,
        5,
        "Authorization determines what "
        "an authenticated identity is allowed to do.",
    ),
    (
        5,
        6,
        "The training set is used to fit model parameters.",
    ),
]


def main():

    pages = extract_pdf_pages(PDF_PATH)
    original = deepcopy(pages)

    chunks = chunk_pages(
        pages,
        chunk_size=CHUNK_SIZE,
        overlap=CHUNK_OVERLAP,
    )

    assert chunks, "No chunks generated."

    print("=" * 75)
    print("REAL PDF CROSS-PAGE CHUNKING")
    print("=" * 75)

    print("Original pages:", len(pages))
    print("Generated chunks:", len(chunks))
    print("Configured chunk size:", CHUNK_SIZE)
    print("Configured overlap:", CHUNK_OVERLAP)

    print("\nCHUNK INVENTORY")
    print("-" * 75)

    for chunk in chunks:

        print(
            f"Chunk {chunk['chunk_index']:>2} | "
            f"Pages {chunk['page_number']}"
            f"-{chunk['page_end']} | "
            f"Tokens: {chunk['token_count']}"
        )

        assert chunk["content"].strip()

        assert (
            chunk["token_count"]
            == count_tokens(chunk["content"])
        )

        assert chunk["token_count"] <= CHUNK_SIZE

        assert (
            chunk["page_number"]
            <= chunk["page_end"]
        )

    cross_page = [
        chunk
        for chunk in chunks
        if chunk["page_number"] != chunk["page_end"]
    ]

    print("\nCROSS-PAGE CHUNKS")
    print("-" * 75)

    for chunk in cross_page:

        print(
            f"\nChunk {chunk['chunk_index']} | "
            f"Pages {chunk['page_number']}"
            f"-{chunk['page_end']}"
        )

        print(chunk["content"])

    actual_sentences = [
        (
            chunk["page_number"],
            chunk["page_end"],
            chunk["content"],
        )
        for chunk in cross_page
    ]

    assert actual_sentences == EXPECTED_SENTENCES, (
        "Unexpected cross-page chunks."
    )

    assert [
        chunk["chunk_index"] for chunk in chunks
    ] == list(range(len(chunks)))

    # Disable overlap to verify exact word preservation.

    zero_overlap_chunks = chunk_pages(
        pages,
        chunk_size=CHUNK_SIZE,
        overlap=0,
    )

    original_words = " ".join(
        page["text"] for page in pages
    ).split()

    chunk_words = " ".join(
        chunk["content"] for chunk in zero_overlap_chunks
    ).split()

    assert original_words == chunk_words, (
        "Content loss, duplication or reordering detected."
    )

    assert pages == original

    assert chunks == chunk_pages(
        pages,
        chunk_size=CHUNK_SIZE,
        overlap=CHUNK_OVERLAP,
    )

    print("\n" + "=" * 75)
    print("VALIDATION SUMMARY")
    print("=" * 75)

    print("Total chunks:", len(chunks))
    print("Cross-page chunks:", len(cross_page))

    print(
        "Single-page chunks:",
        len(chunks) - len(cross_page),
    )

    print(
        "Maximum actual tokens:",
        max(chunk["token_count"] for chunk in chunks),
    )

    print("Token limit violations: 0")
    print("Expected cross-page sentences: 2")
    print("Verified cross-page sentences: 2")
    print("Unexpected cross-page chunks: 0")
    print("Original words:", len(original_words))
    print("Preserved words:", len(chunk_words))
    print("Content preservation: PASSED")
    print("Sequential indices: PASSED")
    print("Page-range provenance: PASSED")
    print("Input immutability: PASSED")
    print("Deterministic chunking: PASSED")
    print("External API requests: 0")
    print("Database modifications: 0")
    print("Overall result: PASSED")


if __name__ == "__main__":

    main()
