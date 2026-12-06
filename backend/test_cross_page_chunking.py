
import unittest
from copy import deepcopy

from app.ingestion.chunker import (
    chunk_pages,
    count_tokens,
)


class TestCrossPageChunking(unittest.TestCase):

    def setUp(self):

        self.pages = [
            {
                "page_number": 4,
                "text": (
                    "Authentication establishes identity. "
                    "Authorization determines what"
                ),
            },
            {
                "page_number": 5,
                "text": (
                    "an authenticated identity is allowed to do. "
                    "The training set is used to fit model"
                ),
            },
            {
                "page_number": 6,
                "text": (
                    "parameters. "
                    "The validation set tunes hyperparameters."
                ),
            },
        ]

    def get_cross_page_chunks(self, chunks):

        return [
            chunk
            for chunk in chunks
            if chunk["page_number"] != chunk["page_end"]
        ]

    def test_authorization_sentence_preserved(self):

        chunks = chunk_pages(self.pages)

        self.assertTrue(
            any(
                chunk["content"] ==
                "Authorization determines what "
                "an authenticated identity is allowed to do."
                for chunk in chunks
            )
        )

    def test_machine_learning_sentence_preserved(self):

        chunks = chunk_pages(self.pages)

        self.assertTrue(
            any(
                chunk["content"] ==
                "The training set is used to fit model parameters."
                for chunk in chunks
            )
        )

    def test_cross_page_provenance(self):

        chunks = chunk_pages(self.pages)

        cross_page = self.get_cross_page_chunks(chunks)

        self.assertEqual(
            [
                (chunk["page_number"], chunk["page_end"])
                for chunk in cross_page
            ],
            [(4, 5), (5, 6)],
        )

    def test_single_page_provenance(self):

        chunks = chunk_pages([
            {
                "page_number": 3,
                "text": "PostgreSQL supports transactions.",
            }
        ])

        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0]["page_number"], 3)
        self.assertEqual(chunks[0]["page_end"], 3)

    def test_exact_record_schema(self):

        chunks = chunk_pages(self.pages)

        expected_keys = {
            "page_number",
            "page_end",
            "chunk_index",
            "content",
            "token_count",
        }

        for chunk in chunks:

            self.assertEqual(
                set(chunk),
                expected_keys,
            )

    def test_sequential_chunk_indices(self):

        chunks = chunk_pages(self.pages)

        self.assertEqual(
            [chunk["chunk_index"] for chunk in chunks],
            list(range(len(chunks))),
        )

    def test_exact_token_counts(self):

        chunks = chunk_pages(self.pages)

        for chunk in chunks:

            self.assertEqual(
                chunk["token_count"],
                count_tokens(chunk["content"]),
            )

    def test_token_limits(self):

        chunks = chunk_pages(
            self.pages,
            chunk_size=10,
            overlap=2,
        )

        for chunk in chunks:

            self.assertLessEqual(
                chunk["token_count"],
                10,
            )

    def test_no_empty_chunks(self):

        chunks = chunk_pages(self.pages)

        self.assertTrue(chunks)

        for chunk in chunks:

            self.assertTrue(chunk["content"].strip())

    def test_valid_page_ranges(self):

        chunks = chunk_pages(self.pages)

        for chunk in chunks:

            self.assertLessEqual(
                chunk["page_number"],
                chunk["page_end"],
            )

    def test_zero_overlap_content_preservation(self):

        chunks = chunk_pages(
            self.pages,
            chunk_size=20,
            overlap=0,
        )

        original_words = " ".join(
            page["text"] for page in self.pages
        ).split()

        chunk_words = " ".join(
            chunk["content"] for chunk in chunks
        ).split()

        self.assertEqual(
            original_words,
            chunk_words,
        )

    def test_input_immutability(self):

        original = deepcopy(self.pages)

        chunk_pages(self.pages)

        self.assertEqual(self.pages, original)

    def test_complete_sentence_boundary(self):

        pages = [
            {
                "page_number": 1,
                "text": "Authentication establishes identity.",
            },
            {
                "page_number": 2,
                "text": "Authorization determines permissions.",
            },
        ]

        chunks = chunk_pages(pages)

        self.assertEqual(len(chunks), 2)

        self.assertEqual(
            self.get_cross_page_chunks(chunks),
            [],
        )

    def test_nonconsecutive_pages(self):

        pages = [
            {
                "page_number": 1,
                "text": "Authorization determines what",
            },
            {
                "page_number": 3,
                "text": "an authenticated identity can do.",
            },
        ]

        chunks = chunk_pages(pages)

        self.assertEqual(
            self.get_cross_page_chunks(chunks),
            [],
        )

    def test_empty_pages(self):

        chunks = chunk_pages([
            {
                "page_number": 1,
                "text": "",
            },
            {
                "page_number": 2,
                "text": "Database security.",
            },
        ])

        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0]["page_number"], 2)
        self.assertEqual(chunks[0]["page_end"], 2)

    def test_empty_input(self):

        self.assertEqual(chunk_pages([]), [])

    def test_deterministic_chunking(self):

        self.assertEqual(
            chunk_pages(self.pages),
            chunk_pages(self.pages),
        )

    def test_oversized_reconstructed_sentence(self):

        chunks = chunk_pages(
            self.pages,
            chunk_size=5,
            overlap=0,
        )

        cross_page = self.get_cross_page_chunks(chunks)

        self.assertGreater(len(cross_page), 2)

        for chunk in cross_page:

            self.assertLessEqual(
                chunk["token_count"],
                5,
            )

        original_words = " ".join(
            page["text"] for page in self.pages
        ).split()

        chunk_words = " ".join(
            chunk["content"] for chunk in chunks
        ).split()

        self.assertEqual(
            original_words,
            chunk_words,
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)
