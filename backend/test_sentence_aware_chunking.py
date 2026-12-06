
import unittest

from app.ingestion.chunker import (
    chunk_text,
    chunk_pages,
    count_tokens,
    get_sentence_overlap,
    split_paragraph_by_sentences,
)


class TestSentenceAwareChunking(unittest.TestCase):

    def setUp(self):

        self.sentences = [
            "Authentication establishes user identity.",
            "Authorization determines access permissions.",
            "Encryption protects confidential information.",
            "Backups provide recoverable copies of data.",
            "Transactions preserve database consistency.",
        ]

        self.paragraph = " ".join(self.sentences)

    def assert_valid_chunks(self, chunks, limit):

        self.assertTrue(chunks)

        for chunk in chunks:

            self.assertTrue(chunk.strip())

            self.assertLessEqual(
                count_tokens(chunk),
                limit,
            )

    def test_complete_sentences_preserved(self):

        chunks = split_paragraph_by_sentences(
            self.paragraph,
            chunk_size=12,
            overlap=0,
        )

        self.assert_valid_chunks(chunks, 12)

        for sentence in self.sentences:

            self.assertTrue(
                any(sentence in chunk for chunk in chunks)
            )

    def test_no_sentence_fragmentation(self):

        chunks = split_paragraph_by_sentences(
            self.paragraph,
            chunk_size=12,
            overlap=0,
        )

        for chunk in chunks:

            self.assertTrue(chunk.endswith("."))

    def test_zero_overlap_content_preservation(self):

        chunks = split_paragraph_by_sentences(
            self.paragraph,
            chunk_size=12,
            overlap=0,
        )

        self.assertEqual(
            " ".join(chunks).split(),
            self.paragraph.split(),
        )

    def test_sentence_overlap_preservation(self):

        previous = [
            "Alpha is available.",
            "Beta is secure.",
        ]

        retained = get_sentence_overlap(
            sentences=previous,
            new_sentence="Gamma is protected.",
            chunk_size=12,
            overlap=5,
        )

        self.assertEqual(
            retained,
            ["Beta is secure."],
        )

    def test_overlap_respects_budget(self):

        retained = get_sentence_overlap(
            sentences=self.sentences,
            new_sentence="Access is restricted.",
            chunk_size=15,
            overlap=7,
        )

        self.assertLessEqual(
            count_tokens(" ".join(retained)),
            7,
        )

        self.assertLessEqual(
            count_tokens(
                " ".join(
                    retained + ["Access is restricted."]
                )
            ),
            15,
        )

    def test_overlap_removed_when_necessary(self):

        sentence = "Authorization determines access permissions."

        retained = get_sentence_overlap(
            sentences=["Authentication establishes identity."],
            new_sentence=sentence,
            chunk_size=count_tokens(sentence),
            overlap=5,
        )

        self.assertEqual(retained, [])

    def test_oversized_sentence_fallback(self):

        sentence = " ".join(
            f"term{i}" for i in range(100)
        ) + "."

        chunks = split_paragraph_by_sentences(
            sentence,
            chunk_size=30,
            overlap=5,
        )

        self.assertGreater(len(chunks), 1)

        self.assert_valid_chunks(chunks, 30)

    def test_oversized_sentence_content_preserved(self):

        sentence = " ".join(
            f"term{i}" for i in range(100)
        ) + "."

        chunks = split_paragraph_by_sentences(
            sentence,
            chunk_size=30,
            overlap=0,
        )

        self.assertEqual(
            " ".join(chunks).split(),
            sentence.split(),
        )

    def test_mixed_sentence_lengths(self):

        long_sentence = " ".join(
            f"term{i}" for i in range(100)
        ) + "."

        text = (
            "Authentication establishes identity. "
            + long_sentence
            + " Backups protect data."
        )

        chunks = split_paragraph_by_sentences(
            text,
            chunk_size=30,
            overlap=0,
        )

        self.assert_valid_chunks(chunks, 30)

        self.assertEqual(
            " ".join(chunks).split(),
            text.split(),
        )

    def test_incomplete_fragment_preserved(self):

        text = (
            "Authentication establishes identity. "
            "Authorization determines what"
        )

        chunks = split_paragraph_by_sentences(
            text,
            chunk_size=8,
            overlap=0,
        )

        self.assertEqual(
            " ".join(chunks).split(),
            text.split(),
        )

    def test_empty_paragraph(self):

        self.assertEqual(
            split_paragraph_by_sentences(""),
            [],
        )

    def test_small_paragraph_unchanged(self):

        text = "PostgreSQL supports transactions."

        self.assertEqual(
            chunk_text(text),
            [text],
        )

    def test_paragraph_boundaries_preserved(self):

        text = (
            "Authentication establishes identity."
            "\n\n"
            "Authorization determines permissions."
        )

        self.assertEqual(
            chunk_text(
                text,
                chunk_size=50,
                overlap=5,
            ),
            [text],
        )

    def test_chunk_text_sentence_integration(self):

        chunks = chunk_text(
            self.paragraph,
            chunk_size=12,
            overlap=0,
        )

        self.assert_valid_chunks(chunks, 12)

        for sentence in self.sentences:

            self.assertTrue(
                any(sentence in chunk for chunk in chunks)
            )

    def test_paragraph_overlap_preserves_sentences(self):

        first = "Authentication establishes identity."
        second = "Authorization determines permissions."

        text = first + "\n\n" + second

        limit = max(
            count_tokens(first),
            count_tokens(second),
        )

        chunks = chunk_text(
            text,
            chunk_size=limit,
            overlap=2,
        )

        self.assertEqual(
            chunks,
            [first, second],
        )

    def test_page_metadata_preservation(self):

        pages = [
            {
                "page_number": 4,
                "text": self.paragraph,
            },
            {
                "page_number": 5,
                "text": "Access is restricted.",
            },
        ]

        chunks = chunk_pages(
            pages,
            chunk_size=12,
            overlap=0,
        )

        self.assertEqual(
            chunks[0]["page_number"],
            4,
        )

        self.assertEqual(
            chunks[-1]["page_number"],
            5,
        )

        self.assertEqual(
            [chunk["chunk_index"] for chunk in chunks],
            list(range(len(chunks))),
        )

    def test_page_token_limits(self):

        chunks = chunk_pages(
            [
                {
                    "page_number": 1,
                    "text": self.paragraph,
                }
            ],
            chunk_size=12,
            overlap=0,
        )

        for chunk in chunks:

            self.assertEqual(
                chunk["token_count"],
                count_tokens(chunk["content"]),
            )

            self.assertLessEqual(
                chunk["token_count"],
                12,
            )

    def test_deterministic_chunking(self):

        first = chunk_text(
            self.paragraph,
            chunk_size=12,
            overlap=5,
        )

        second = chunk_text(
            self.paragraph,
            chunk_size=12,
            overlap=5,
        )

        self.assertEqual(first, second)


if __name__ == "__main__":

    unittest.main(verbosity=2)
