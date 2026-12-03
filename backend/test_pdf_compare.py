import pymupdf

PDF_PATH = "uploads/d7aa745f-1d7c-47c3-87a0-0c6c47e240bb.pdf"

with pymupdf.open(PDF_PATH) as pdf:
    page = pdf[1]

    print("PLAIN TEXT")
    print(page.get_text("text", sort=True))

    print("\nDICT TEXT")
    data = page.get_text("dict", sort=True)

    for block in data["blocks"]:
        for line in block.get("lines", []):
            for span in line["spans"]:
                print(repr(span["text"]))