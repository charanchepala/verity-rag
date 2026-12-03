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
                text = "".join(char["c"] for char in chars)

                if "aunique" in text:
                    print("Span:", repr(text))
                    print("\nCharacter coordinates:")

                    for i, char in enumerate(chars):
                        x0, y0, x1, y1 = char["bbox"]

                        if char["c"] in "aunique":
                            print(
                                repr(char["c"]),
                                "x0:", round(x0, 2),
                                "x1:", round(x1, 2)
                            )

                            if i > 0:
                                previous_x1 = chars[i - 1]["bbox"][2]
                                gap = x0 - previous_x1
                                print("  Gap from previous character:", round(gap, 2))