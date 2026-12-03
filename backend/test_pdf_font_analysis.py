from collections import defaultdict

import pdfplumber

PDF_PATH = "uploads/d7aa745f-1d7c-47c3-87a0-0c6c47e240bb.pdf"

with pdfplumber.open(PDF_PATH) as pdf:
    for page_number in [2, 5]:
        page = pdf.pages[page_number - 1]

        words = page.extract_words(
            x_tolerance=3,
            y_tolerance=3,
            keep_blank_chars=False,
            extra_attrs=["size", "fontname"]
        )

        lines = defaultdict(list)

        for word in words:
            lines[round(word["top"], 3)].append(word)

        reconstructed_lines = []

        for top in sorted(lines):
            line_words = sorted(lines[top], key=lambda word: word["x0"])

            text = " ".join(word["text"] for word in line_words)
            sizes = sorted({word["size"] for word in line_words})
            fonts = sorted({word["fontname"] for word in line_words})

            reconstructed_lines.append({
                "top": top,
                "text": text,
                "sizes": sizes,
                "fonts": fonts
            })

        print(f"\n{'=' * 70}")
        print(f"PAGE {page_number} — FONT ANALYSIS")
        print("=" * 70)

        for i in range(1, len(reconstructed_lines)):
            previous = reconstructed_lines[i - 1]
            current = reconstructed_lines[i]

            gap = current["top"] - previous["top"]

            if gap > 18:
                print(f"\nGap: {gap:.3f} points")
                print(f"Previous: {previous['text']}")
                print(f"  Sizes: {previous['sizes']}")
                print(f"  Fonts: {previous['fonts']}")
                print(f"Current: {current['text']}")
                print(f"  Sizes: {current['sizes']}")
                print(f"  Fonts: {current['fonts']}")