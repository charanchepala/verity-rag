
from collections import defaultdict

import pdfplumber

PDF_PATH = "uploads/d7aa745f-1d7c-47c3-87a0-0c6c47e240bb.pdf"

with pdfplumber.open(PDF_PATH) as pdf:
    for page_number in [1, 2, 5]:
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

        reconstructed = []

        for top in sorted(lines):
            line_words = sorted(lines[top], key=lambda w: w["x0"])
            text = " ".join(w["text"] for w in line_words).strip()

            reconstructed.append({
                "top": top,
                "text": text,
                "size": line_words[0]["size"],
                "font": line_words[0]["fontname"]
            })

        print(f"\n{'=' * 70}")
        print(f"PAGE {page_number}")
        print("=" * 70)

        for previous, current in zip(reconstructed, reconstructed[1:]):
            gap = current["top"] - previous["top"]

            if gap >= 18:
                print(f"\nGap: {gap:.3f}")
                print(f"Previous: {previous['text']}")
                print(f"Current:  {current['text']}")
