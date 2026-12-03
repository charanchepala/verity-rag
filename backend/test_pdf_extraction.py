import pymupdf

from app.ingestion.pdf_extractor import extract_pdf_pages


# Generate a temporary two-page PDF
pdf_path = "test_document.pdf"

with pymupdf.open() as pdf:

    page1 = pdf.new_page()
    page1.insert_text((72, 72), "This is page one of VerityRAG.")

    page2 = pdf.new_page()
    page2.insert_text((72, 72), "This is page two of VerityRAG.")

    pdf.save(pdf_path)


# Extract PDF content
pages = extract_pdf_pages(pdf_path)

for page in pages:
    print(f"\nPage {page['page_number']}:")
    print(page["text"])

print("\nPDF extraction test successful!")