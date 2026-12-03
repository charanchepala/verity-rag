
from app.ingestion.pdf_extractor import extract_pdf_pages
from app.ingestion.chunker import chunk_pages

PDF_PATH = "uploads/d7aa745f-1d7c-47c3-87a0-0c6c47e240bb.pdf"

pages = extract_pdf_pages(PDF_PATH)
chunks = chunk_pages(pages, chunk_size=500, overlap=100)

for page in pages:
    page_number = page["page_number"]
    page_text = page["text"]

    page_chunks = [
        chunk["content"]
        for chunk in chunks
        if chunk["page_number"] == page_number
    ]

    combined = "\n".join(page_chunks)

    missing_lines = []

    for line in page_text.splitlines():
        line = line.strip()

        if line and line not in combined:
            missing_lines.append(line)

    print(f"\nPage {page_number}")
    print("Missing non-empty lines:", len(missing_lines))

    for line in missing_lines:
        print("MISSING:", line)

print("\nContent preservation test completed.")
