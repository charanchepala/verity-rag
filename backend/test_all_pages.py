from app.ingestion.pdf_extractor import extract_pdf_pages

pages = extract_pdf_pages(
    "uploads/d7aa745f-1d7c-47c3-87a0-0c6c47e240bb.pdf"
)

for page in pages:
    print(
        f"\nPAGE {page['page_number']} "
        f"| Characters: {len(page['text'])} "
        f"| Lines: {len(page['text'].splitlines())}"
    )
    print("-" * 60)
    print(page["text"])