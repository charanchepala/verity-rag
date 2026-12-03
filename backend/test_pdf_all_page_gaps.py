from collections import Counter, defaultdict

import pdfplumber

PDF_PATH = "uploads/d7aa745f-1d7c-47c3-87a0-0c6c47e240bb.pdf"

with pdfplumber.open(PDF_PATH) as pdf:
    for page_number, page in enumerate(pdf.pages, start=1):
        words = page.extract_words(
            x_tolerance=3,
            y_tolerance=3,
            keep_blank_chars=False
        )

        lines = defaultdict(list)

        for word in words:
            lines[round(word["top"], 3)].append(word)

        reconstructed_lines = []

        for top in sorted(lines):
            line_words = sorted(lines[top], key=lambda word: word["x0"])
            line_text = " ".join(word["text"] for word in line_words)
            reconstructed_lines.append((top, line_text))

        gaps = [
            round(reconstructed_lines[i][0] - reconstructed_lines[i - 1][0], 3)
            for i in range(1, len(reconstructed_lines))
        ]

        print(f"\n{'=' * 65}")
        print(f"PAGE {page_number}")
        print(f"{'=' * 65}")

        print("\nGAP FREQUENCY:")
        for gap, count in sorted(Counter(gaps).items()):
            print(f"{gap:8.3f} points : {count} occurrences")

        print("\nLARGER GAPS AND THEIR LINE TRANSITIONS:")
        for i in range(1, len(reconstructed_lines)):
            previous_top, previous_text = reconstructed_lines[i - 1]
            current_top, current_text = reconstructed_lines[i]

            gap = current_top - previous_top

            if gap > 15:
                print(f"\nGap: {gap:.3f}")
                print(f"Previous: {previous_text}")
                print(f"Current:  {current_text}")