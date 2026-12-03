
import pymupdf

PDF_PATH = "uploads/d7aa745f-1d7c-47c3-87a0-0c6c47e240bb.pdf"

targets = ["Aunique", "no longerhave", "Aunique salt", "adatabase"]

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

                if any(target in text for target in targets):
                    print("\nTEXT:", repr(text))

                    for i, char in enumerate(chars):
                        if char["c"] == " " or (
                            i > 0 and chars[i - 1]["c"] == " "
                        ):
                            continue

                        x0, y0, x1, y1 = char["bbox"]

                        print(
                            f"{char['c']!r}: "
                            f"width={x1 - x0:.3f}, "
                            f"x0={x0:.3f}, x1={x1:.3f}"
                        )
