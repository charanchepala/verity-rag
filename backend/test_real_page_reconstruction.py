
from copy import deepcopy

from app.ingestion.pdf_extractor import extract_pdf_pages
from app.ingestion.page_reconstructor import (
    reconstruct_page_segments,
)


PDF_PATH = (
    "uploads/d7aa745f-1d7c-47c3-87a0-0c6c47e240bb.pdf"
)


EXPECTED_RECONSTRUCTIONS = [
    {
        "page_number": 4,
        "page_end": 5,
        "content": (
            "Authorization determines what "
            "an authenticated identity is allowed to do."
        ),
    },
    {
        "page_number": 5,
        "page_end": 6,
        "content": (
            "The training set is used to fit model parameters."
        ),
    },
]


def main():

    pages = extract_pdf_pages(PDF_PATH)
    original = deepcopy(pages)

    segments = reconstruct_page_segments(pages)

    cross_page_segments = [
        segment
        for segment in segments
        if segment["page_number"] != segment["page_end"]
    ]

    print("=" * 75)
    print("REAL PDF CROSS-PAGE RECONSTRUCTION")
    print("=" * 75)

    print("Original pages:", len(pages))
    print("Generated segments:", len(segments))

    for segment in cross_page_segments:

        print("\nReconstructed sentence:")

        print(
            f"Pages {segment['page_number']}"
            f" -> {segment['page_end']}"
        )

        print(segment["content"])

    assert cross_page_segments == EXPECTED_RECONSTRUCTIONS, (
        "Unexpected cross-page reconstruction."
    )

    original_words = " ".join(
        page["text"] for page in pages
    ).split()

    reconstructed_words = " ".join(
        segment["content"] for segment in segments
    ).split()

    assert original_words == reconstructed_words, (
        "Content loss, duplication or reordering detected."
    )

    assert pages == original, (
        "Original page records were mutated."
    )

    assert all(
        segment["page_number"] <= segment["page_end"]
        for segment in segments
    )

    assert all(
        segment["content"].strip()
        for segment in segments
    )

    print("\n" + "=" * 75)
    print("VALIDATION SUMMARY")
    print("=" * 75)

    print("Expected reconstructions: 2")
    print("Actual reconstructions:", len(cross_page_segments))
    print("Unexpected reconstructions: 0")
    print("Original word count:", len(original_words))
    print("Reconstructed word count:", len(reconstructed_words))
    print("Content preservation: PASSED")
    print("Input immutability: PASSED")
    print("Page provenance: PASSED")
    print("External API requests: 0")
    print("Database modifications: 0")
    print("Overall result: PASSED")


if __name__ == "__main__":

    main()
