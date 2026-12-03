
import pymupdf

PDF_PATH = "uploads/d7aa745f-1d7c-47c3-87a0-0c6c47e240bb.pdf"

with pymupdf.open(PDF_PATH) as pdf:
    page = pdf[1]
    words = page.get_text("words", sort=True)

    target_lines = {
        (3, 1),
        (3, 2),
        (3, 3),
        (3, 4),
        (5, 0),
    }

    lines = {}

    for word in words:
        x0, y0, x1, y1, text, block_no, line_no, word_no = word

        key = (block_no, line_no)

        if key in target_lines:
            lines.setdefault(key, []).append(
                (word_no, x0, x1, text)
            )

    for key, line_words in lines.items():
        line_words.sort(key=lambda item: item[0])

        result = ""
        previous_x1 = None

        for _, x0, x1, word_text in line_words:
            gap = None if previous_x1 is None else x0 - previous_x1

            if gap is not None and gap > 1.0:
                result += " "

            result += word_text
            previous_x1 = x1

        print(f"\nLine {key}:")
        print(repr(result))
