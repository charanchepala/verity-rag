import pdfplumber
from collections import defaultdict

PDF_PATH = "uploads/d7aa745f-1d7c-47c3-87a0-0c6c47e240bb.pdf"

with pdfplumber.open(PDF_PATH) as pdf:
    page = pdf.pages[1]

    words = page.extract_words(
        x_tolerance=3,
        y_tolerance=3,
        keep_blank_chars=False
    )

    lines = defaultdict(list)

    for word in words:
        line_key = round(word["top"], 3)
        lines[line_key].append(word)

    reconstructed_lines = []

    for top in sorted(lines):
        line_words = sorted(
            lines[top],
            key=lambda word: word["x0"]
        )

        line_text = " ".join(
            word["text"] for word in line_words
        )

        reconstructed_lines.append(line_text)

    print("RECONSTRUCTED PAGE")
    print("=" * 70)

    for line in reconstructed_lines:
        print(line)