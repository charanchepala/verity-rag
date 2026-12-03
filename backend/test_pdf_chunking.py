from app.ingestion.pdf_extractor import extract_pdf_pages
from app.ingestion.chunker import (
    chunk_pages,
    split_into_paragraphs,
    count_tokens
)

PDF_PATH = "uploads/d7aa745f-1d7c-47c3-87a0-0c6c47e240bb.pdf"

pages = extract_pdf_pages(PDF_PATH)

print("PDF extraction and chunking inspection")
print("=" * 50)

print("Total pages:", len(pages))

for page in pages[:2]:
    print(f"\nPAGE {page['page_number']}")
    print("-" * 40)

    print("Extracted text preview:")
    print(repr(page["text"][:1000]))

    paragraphs = split_into_paragraphs(page["text"])

    print("\nParagraphs detected:", len(paragraphs))

    for index, paragraph in enumerate(paragraphs[:5]):
        print(f"\nParagraph {index}:")
        print(paragraph[:250])

chunks = chunk_pages(pages)

print("\n\nCHUNKING RESULTS")
print("=" * 50)

print("Total chunks:", len(chunks))

for chunk in chunks[:5]:
    print(
        f"\nChunk {chunk['chunk_index']} | "
        f"Page {chunk['page_number']} | "
        f"Tokens {count_tokens(chunk['content'])}"
    )
    print(chunk["content"][:400])