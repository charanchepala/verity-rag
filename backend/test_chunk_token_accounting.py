
import unittest

from app.ingestion.chunker import (
    chunk_text,
    chunk_pages,
    count_tokens,
    get_overlap_text,
    split_long_paragraph,
    fit_overlap,
)


class TestChunkTokenAccounting(unittest.TestCase):

    def assert_valid_chunks(self, chunks, limit):

        self.assertTrue(chunks)

        for chunk in chunks:

            self.assertTrue(chunk.strip())

            self.assertLessEqual(
                count_tokens(chunk),
                limit,
            )

    def test_long_repeated_text(self):

        text = " ".join(["VerityRAG"] * 1200)

        chunks = chunk_text(
            text,
            chunk_size=500,
            overlap=100,
        )

        self.assert_valid_chunks(chunks, 500)

    def test_paragraph_separator_accounting(self):

        text = "\n\n".join(
            f"Paragraph {i} contains useful information."
            for i in range(50)
        )

        chunks = chunk_text(
            text,
            chunk_size=30,
            overlap=5,
        )

        self.assert_valid_chunks(chunks, 30)

    def test_small_token_limit(self):

        text = " ".join(
            f"term{i}" for i in range(100)
        )

        chunks = chunk_text(
            text,
            chunk_size=10,
            overlap=3,
        )

        self.assert_valid_chunks(chunks, 10)

    def test_high_overlap(self):

        text = " ".join(
            f"word{i}" for i in range(100)
        )

        chunks = chunk_text(
            text,
            chunk_size=20,
            overlap=19,
        )

        self.assert_valid_chunks(chunks, 20)

    def test_zero_overlap(self):

        words = [
            f"term{i}" for i in range(100)
        ]

        chunks = chunk_text(
            " ".join(words),
            chunk_size=20,
            overlap=0,
        )

        self.assert_valid_chunks(chunks, 20)

        self.assertEqual(
            " ".join(chunks).split(),
            words,
        )

    def test_overlap_limit(self):

        overlap = get_overlap_text(
            "one two three four five six seven",
            overlap=3,
        )

        self.assertLessEqual(
            count_tokens(overlap),
            3,
        )

    def test_overlap_capacity_reduction(self):

        previous = "one two three four five"
        new_text = "six seven eight nine ten"

        limit = count_tokens(new_text)

        retained = fit_overlap(
            previous_text=previous,
            new_text=new_text,
            chunk_size=limit,
            overlap=4,
        )

        candidate = (
            f"{retained} {new_text}"
            if retained
            else new_text
        )

        self.assertLessEqual(
            count_tokens(candidate),
            limit,
        )

    def test_unicode_text(self):

        text = (
            "Database security — confidentiality, "
            "integrity, availability. "
        ) * 100

        chunks = chunk_text(
            text,
            chunk_size=40,
            overlap=8,
        )

        self.assert_valid_chunks(chunks, 40)

    def test_special_token_literal(self):

        text = "Example literal: <|endoftext|>"

        chunks = chunk_text(
            text,
            chunk_size=30,
            overlap=0,
        )

        self.assertEqual(chunks, [text])

    def test_empty_text(self):

        self.assertEqual(chunk_text(""), [])

    def test_whitespace_text(self):

        self.assertEqual(
            chunk_text(" \n\t "),
            [],
        )

    def test_invalid_chunk_size(self):

        with self.assertRaises(ValueError):

            chunk_text(
                "Example",
                chunk_size=0,
                overlap=0,
            )

    def test_invalid_overlap(self):

        with self.assertRaises(ValueError):

            chunk_text(
                "Example",
                chunk_size=10,
                overlap=10,
            )

    def test_invalid_chunk_size_type(self):

        with self.assertRaises(TypeError):

            chunk_text(
                "Example",
                chunk_size=10.5,
                overlap=0,
            )

    def test_oversized_single_word(self):

        word = "abcdefghijklmnopqrstuvwxyz" * 100

        with self.assertRaises(ValueError):

            split_long_paragraph(
                word,
                chunk_size=5,
                overlap=0,
            )

    def test_content_preservation_with_overlap(self):

        words = [
            f"unique{i}" for i in range(100)
        ]

        chunks = chunk_text(
            " ".join(words),
            chunk_size=30,
            overlap=5,
        )

        reconstructed = []

        for chunk in chunks:

            current = chunk.split()
            shared = 0

            for size in range(
                1,
                min(len(reconstructed), len(current)) + 1,
            ):

                if reconstructed[-size:] == current[:size]:

                    shared = size

            reconstructed.extend(current[shared:])

        self.assertEqual(reconstructed, words)

    def test_paragraph_boundaries(self):

        text = (
            "Password management protects credentials."
            "\n\n"
            "Account recovery verifies ownership."
        )

        chunks = chunk_text(
            text,
            chunk_size=50,
            overlap=5,
        )

        self.assertEqual(chunks, [text])

    def test_page_metadata_preservation(self):

        pages = [
            {
                "page_number": 1,
                "text": "First page content.",
            },
            {
                "page_number": 2,
                "text": "Second page content.",
            },
        ]

        chunks = chunk_pages(
            pages,
            chunk_size=30,
            overlap=5,
        )

        self.assertEqual(
            [chunk["page_number"] for chunk in chunks],
            [1, 2],
        )

        self.assertEqual(
            [chunk["chunk_index"] for chunk in chunks],
            [0, 1],
        )

    def test_exact_record_token_counts(self):

        pages = [
            {
                "page_number": 1,
                "text": " ".join(
                    f"term{i}" for i in range(100)
                ),
            }
        ]

        chunks = chunk_pages(
            pages,
            chunk_size=30,
            overlap=5,
        )

        for chunk in chunks:

            self.assertEqual(
                chunk["token_count"],
                count_tokens(chunk["content"]),
            )

            self.assertLessEqual(
                chunk["token_count"],
                30,
            )

    def test_empty_pages(self):

        pages = [
            {"page_number": 1, "text": ""},
            {"page_number": 2, "text": "Actual content."},
        ]

        chunks = chunk_pages(
            pages,
            chunk_size=30,
            overlap=5,
        )

        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0]["page_number"], 2)
        self.assertEqual(chunks[0]["chunk_index"], 0)


if __name__ == "__main__":

    unittest.main(verbosity=2)
