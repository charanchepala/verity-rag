import pdfplumber

PDF_PATH = "uploads/d7aa745f-1d7c-47c3-87a0-0c6c47e240bb.pdf"

with pdfplumber.open(PDF_PATH) as pdf:
    page = pdf.pages[0]

    text = page.extract_text(
        x_tolerance=3,
        y_tolerance=3
    )

    print("ORIGINAL:")
    print(text)

    print("\nNORMALIZED:")
    normalized = text.replace("(cid:127)", "•")
    print(normalized)