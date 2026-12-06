
from pathlib import Path

from app.ingestion.pdf_extractor import extract_pdf_pages
from app.ingestion.sentence_splitter import split_into_sentences
from app.ingestion.chunker import count_tokens


PDF_PATH = Path(
    "uploads/d7aa745f-1d7c-47c3-87a0-0c6c47e240bb.pdf"
)


def inspect_page_boundaries(pages):

    print("=" * 75)
    print("CROSS-PAGE BOUNDARY DIAGNOSTIC")
    print("=" * 75)

    print("Total pages:", len(pages))

    for index in range(len(pages) - 1):

        current = pages[index]
        following = pages[index + 1]

        current_number = current["page_number"]
        following_number = following["page_number"]

        current_text = current["text"].strip()
        following_text = following["text"].strip()

        current_lines = [
            line.strip()
            for line in current_text.splitlines()
            if line.strip()
        ]

        following_lines = [
            line.strip()
            for line in following_text.splitlines()
            if line.strip()
        ]

        current_sentences = split_into_sentences(
            current_text
        )

        following_sentences = split_into_sentences(
            following_text
        )

        print("\n" + "=" * 75)

        print(
            f"BOUNDARY: PAGE {current_number}"
            f" -> PAGE {following_number}"
        )

        print("=" * 75)

        print("\nLAST FIVE NON-EMPTY LINES:")

        for line in current_lines[-5:]:
            print(repr(line))

        print("\nFIRST FIVE NON-EMPTY LINES:")

        for line in following_lines[:5]:
            print(repr(line))

        print("\nLAST DETECTED SENTENCE:")

        if current_sentences:

            last_sentence = current_sentences[-1]

            print(repr(last_sentence))

            print(
                "Tokens:",
                count_tokens(last_sentence),
            )

        else:

            print("None")

        print("\nFIRST DETECTED SENTENCE:")

        if following_sentences:

            first_sentence = following_sentences[0]

            print(repr(first_sentence))

            print(
                "Tokens:",
                count_tokens(first_sentence),
            )

        else:

            print("None")

        print("\nSTRUCTURAL INFORMATION:")

        print(
            "Consecutive pages:",
            following_number == current_number + 1,
        )

        print(
            "Previous page empty:",
            not bool(current_text),
        )

        print(
            "Following page empty:",
            not bool(following_text),
        )

        print(
            "Previous page ends with punctuation:",
            current_text.endswith((".", "!", "?")),
        )

        print(
            "Following page starts lowercase:",
            bool(following_text)
            and following_text[0].islower(),
        )

    print("\n" + "=" * 75)
    print("DIAGNOSTIC SUMMARY")
    print("=" * 75)

    print("Pages inspected:", len(pages))

    print(
        "Boundaries inspected:",
        max(0, len(pages) - 1),
    )

    print("External API requests: 0")
    print("Database modifications: 0")
    print("Diagnostic completed.")


def main():

    if not PDF_PATH.is_file():

        raise FileNotFoundError(
            f"Benchmark PDF not found: {PDF_PATH}"
        )

    pages = extract_pdf_pages(str(PDF_PATH))

    inspect_page_boundaries(pages)


if __name__ == "__main__":

    main()
