import pymupdf

PDF_PATH = "uploads/d7aa745f-1d7c-47c3-87a0-0c6c47e240bb.pdf"

with pymupdf.open(PDF_PATH) as pdf:
    page = pdf[1]

    blocks = page.get_text("blocks", sort=True)

    print("PDF block-level extraction")
    print("=" * 60)
    print("Total blocks:", len(blocks))

    for index, block in enumerate(blocks):
        x0, y0, x1, y1, text, block_no, block_type = block[:7]

        print(f"\nBlock {index} | Original block ID: {block_no}")
        print("Text:", repr(text.strip()))