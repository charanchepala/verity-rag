import pdfplumber

PDF_PATH = "uploads/d7aa745f-1d7c-47c3-87a0-0c6c47e240bb.pdf"

with pdfplumber.open(PDF_PATH) as pdf:
    page = pdf.pages[0]

    print("PAGE 1 — RAW CHARACTERS AROUND BULLETS")
    print("=" * 70)

    for char in page.chars:
        if 225 <= char["top"] <= 250:
            print(
                f"text={repr(char['text'])} "
                f"font={char['fontname']} "
                f"size={char['size']:.2f} "
                f"x0={char['x0']:.2f} "
                f"x1={char['x1']:.2f}"
            )