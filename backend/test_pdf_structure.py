
import pymupdf

PDF_PATH = "uploads/d7aa745f-1d7c-47c3-87a0-0c6c47e240bb.pdf"

with pymupdf.open(PDF_PATH) as pdf:
    page = pdf[1]
    data = page.get_text("dict", sort=True)

    print("PDF STRUCTURE INSPECTION")
    print("=" * 70)

    for block_index, block in enumerate(data["blocks"]):
        if "lines" not in block:
            continue

        print(f"\nBLOCK {block_index}")

        for line_index, line in enumerate(block["lines"]):
            for span in line["spans"]:
                print(
                    f"Text: {span['text']!r} | "
                    f"Font: {span['font']} | "
                    f"Size: {span['size']} | "
                    f"BBox: {span['bbox']}"
                )
