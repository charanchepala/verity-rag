
from app.ingestion.pdf_extractor import extract_pdf_pages

PDF_PATH = "uploads/d7aa745f-1d7c-47c3-87a0-0c6c47e240bb.pdf"

pages = extract_pdf_pages(PDF_PATH)

print(f"Total pages: {len(pages)}")

for page in pages:
    print("\n" + "=" * 80)
    print(f"PAGE {page['page_number']}")
    print("=" * 80)
    print(page["text"])

    print("\nBlank-line count:", page["text"].count("\n\n"))
    print("Character count:", len(page["text"]))
