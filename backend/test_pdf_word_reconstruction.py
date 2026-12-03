import pymupdf

PDF_PATH = "uploads/d7aa745f-1d7c-47c3-87a0-0c6c47e240bb.pdf"

with pymupdf.open(PDF_PATH) as pdf:
    page = pdf[1]
    words = page.get_text("words", sort=True)

    lines = {}

    for word in words:
        if word[4] == "accounts.":
            print("accounts. right edge:", word[2])

        if word[4] == "A" and word[5] == 3 and word[6] == 3:
            print("A left edge:", word[0])

    for key, line_words in lines.items():
        line_words.sort(key=lambda item: item[0])

        reconstructed = " ".join(
            text for _, text in line_words
        )

        if "accounts." in reconstructed or "also be stored" in reconstructed:
            print(f"\nLine {key}:")
            print(repr(reconstructed))