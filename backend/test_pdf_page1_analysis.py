from collections import defaultdict

import pdfplumber

PDF_PATH = "uploads/d7aa745f-1d7c-47c3-87a0-0c6c47e240bb.pdf"

with pdfplumber.open(PDF_PATH) as pdf:
    page = pdf.pages[0]

    words = page.extract_words(
        x_tolerance=3,
        y_tolerance=3,
        keep_blank_chars=False,
        extra_attrs=["size", "fontname"]
    )

    lines = defaultdict(list)

    for word in words:
        lines[round(word["top"], 3)].append(word)

    print("=" * 80)
    print("PAGE 1 — LINE, FONT AND BULLET ANALYSIS")
    print("=" * 80)

    for top in sorted(lines):
        line_words = sorted(lines[top], key=lambda word: word["x0"])

        text = " ".join(word["text"] for word in line_words)
        sizes = sorted({round(word["size"], 2) for word in line_words})
        fonts = sorted({word["fontname"] for word in line_words})

        print(f"\nTop: {top:.3f}")
        print(f"Text: {text}")
        print(f"Sizes: {sizes}")
        print(f"Fonts: {fonts}")

    print("\n" + "=" * 80)
    print("PAGE 1 — CHARACTER INSPECTION")
    print("=" * 80)

    for char in page.chars:
        if char["text"] in ["•", "\x7f", "●", "▪"]:
            print({
                "text": repr(char["text"]),
                "fontname": char["fontname"],
                "size": round(char["size"], 2),
                "x0": round(char["x0"], 2),
                "top": round(char["top"], 2)
            })