from collections import defaultdict

import pdfplumber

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
        line_words = sorted(lines[top], key=lambda word: word["x0"])
        line_text = " ".join(word["text"] for word in line_words)
        reconstructed_lines.append((top, line_text))

    print("VERTICAL GAP ANALYSIS — PAGE 2")
    print("=" * 70)

    for index in range(1, len(reconstructed_lines)):
        previous_top, previous_text = reconstructed_lines[index - 1]
        current_top, current_text = reconstructed_lines[index]

        gap = current_top - previous_top

        print(f"\nGap: {gap:.3f} points")
        print(f"Previous: {previous_text}")
        print(f"Current:  {current_text}")