from app.ingestion.pdf_extractor import extract_pdf_pages

PDF_PATH = "uploads/d7aa745f-1d7c-47c3-87a0-0c6c47e240bb.pdf"

pages = extract_pdf_pages(PDF_PATH)

for page in pages[1:2]:
    print(f"PAGE {page['page_number']}")
    print("=" * 60)

    for index, line in enumerate(page["text"].splitlines()):
        print(f"{index:03}: {line!r}")