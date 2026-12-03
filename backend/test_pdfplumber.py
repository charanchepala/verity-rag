import pdfplumber

PDF_PATH = "uploads/d7aa745f-1d7c-47c3-87a0-0c6c47e240bb.pdf"

with pdfplumber.open(PDF_PATH) as pdf:
    page = pdf.pages[1]

    words = page.extract_words(
        x_tolerance=3,
        y_tolerance=3,
        keep_blank_chars=False
    )

    target_lines = [114.807, 156.807, 473.807]

    for target_top in target_lines:
        line_words = [
            word for word in words
            if round(word["top"], 3) == target_top
        ]

        line_words.sort(key=lambda word: word["x0"])

        print(f"\nTOP: {target_top}")
        print("WORDS:", [word["text"] for word in line_words])

        reconstructed = " ".join(
            word["text"] for word in line_words
        )

        print("RESULT:", repr(reconstructed))