import pymupdf

PDF_PATH = "uploads/d7aa745f-1d7c-47c3-87a0-0c6c47e240bb.pdf"

with pymupdf.open(PDF_PATH) as pdf:
    page = pdf[1]
    data = page.get_text("rawdict", sort=True)

    for block in data["blocks"]:
        if block.get("type") != 0:
            continue

        for line in block["lines"]:
            for span in line["spans"]:
                chars = span["chars"]

                text = "".join(
                    char["c"] for char in chars
                )

                if any(
                    word in text.lower()
                    for word in ["unique", "accounts"]
                ):
                    print("\nSpan:", repr(text))

                    for char in chars:
                        x0, y0, x1, y1 = char["bbox"]

                        print(
                            repr(char["c"]),
                            round(x0, 2),
                            round(x1, 2)
                        )