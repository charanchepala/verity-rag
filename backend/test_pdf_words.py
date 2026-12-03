import pymupdf

PDF_PATH = "uploads/d7aa745f-1d7c-47c3-87a0-0c6c47e240bb.pdf"

with pymupdf.open(PDF_PATH) as pdf:
    page = pdf[1]

    words = page.get_text("words", sort=True)

    print("Word-level extraction")
    print("=" * 60)

    for word in words:
        x0, y0, x1, y1, text, block, line, word_no = word

        if 4 <= line <= 15:
            print(
                f"Block: {block} | Line: {line} | "
                f"Word: {word_no} | Text: {text!r}"
            )