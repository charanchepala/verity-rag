
import re
from pathlib import Path
from collections import defaultdict

import pdfplumber


FOOTER_PATTERN = re.compile(
    r"^VerityRAG\s*[—-]\s*Retrieval Testing Knowledge Base Page \d+$"
)

PARAGRAPH_GAP = 23.0


def extract_pdf_pages(file_path: str | Path, *, max_pages: int | None = None) -> list[dict]:
    """
    Extract PDF text using pdfplumber.

    Reconstructs lines, detects paragraph boundaries using
    vertical spacing, preserves page numbers, and removes
    known page footers.
    """

    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(f"PDF not found: {file_path}")

    if file_path.suffix.lower() != ".pdf":
        raise ValueError("Only PDF files are supported.")

    pages = []

    try:
        with pdfplumber.open(file_path) as pdf:
            if max_pages is not None and len(pdf.pages) > max_pages:
                raise ValueError("PDF exceeds the page limit.")

            for page_number, page in enumerate(pdf.pages, start=1):

                words = page.extract_words(
                    x_tolerance=3,
                    y_tolerance=3,
                    keep_blank_chars=False,
                    extra_attrs=["size", "fontname"]
                )

                lines = defaultdict(list)

                for word in words:
                    line_key = round(word["top"], 3)
                    lines[line_key].append(word)

                reconstructed_lines = []

                for top in sorted(lines):

                    line_words = sorted(
                        lines[top],
                        key=lambda word: word["x0"]
                    )

                    line_text = " ".join(
                        word["text"] for word in line_words
                    ).strip()

                    if not line_text:
                        continue

                    if FOOTER_PATTERN.match(line_text):
                        continue

                    reconstructed_lines.append({
                        "top": top,
                        "text": line_text,
                    })

                page_lines = []

                for index, line in enumerate(reconstructed_lines):

                    if index > 0:
                        previous = reconstructed_lines[index - 1]

                        vertical_gap = line["top"] - previous["top"]

                        if vertical_gap >= PARAGRAPH_GAP:
                            page_lines.append("")

                    page_lines.append(line["text"])

                text = "\n".join(page_lines).strip()

                # Normalize the known bullet artifact in this PDF.
                text = text.replace("(cid:127)", "•")

                pages.append({
                    "page_number": page_number,
                    "text": text
                })

    except Exception as error:
        if isinstance(error, (ValueError, FileNotFoundError)):
            raise

        raise ValueError(
            "The supplied file could not be read as a valid PDF."
        ) from error

    if not any(page["text"] for page in pages):
        raise ValueError(
            "No extractable text found. "
            "The PDF may contain scanned images."
        )

    return pages
