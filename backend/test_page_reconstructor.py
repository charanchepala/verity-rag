
import unittest
from copy import deepcopy

from app.ingestion.page_reconstructor import (
    reconstruct_page_segments,
    is_plausible_continuation,
    ends_with_sentence_punctuation,
)


class TestPageReconstructor(unittest.TestCase):

    def make_pages(
        self,
        first,
        second,
        first_number=1,
        second_number=2,
    ):

        return [
            {
                "page_number": first_number,
                "text": first,
            },
            {
                "page_number": second_number,
                "text": second,
            },
        ]

    def cross_page_segments(self, segments):

        return [
            segment
            for segment in segments
            if segment["page_number"] != segment["page_end"]
        ]

    def test_authorization_reconstruction(self):

        pages = self.make_pages(
            "Authorization determines what",
            "an authenticated identity is allowed to do.",
            4,
            5,
        )

        self.assertEqual(
            reconstruct_page_segments(pages),
            [{
                "page_number": 4,
                "page_end": 5,
                "content": (
                    "Authorization determines what "
                    "an authenticated identity is allowed to do."
                ),
            }],
        )

    def test_machine_learning_reconstruction(self):

        pages = self.make_pages(
            "The training set is used to fit model",
            "parameters.",
            5,
            6,
        )

        segments = reconstruct_page_segments(pages)

        self.assertEqual(len(segments), 1)

        self.assertEqual(
            segments[0]["content"],
            "The training set is used to fit model parameters.",
        )

        self.assertEqual(segments[0]["page_number"], 5)
        self.assertEqual(segments[0]["page_end"], 6)

    def test_complete_sentence_boundary(self):

        pages = self.make_pages(
            "Authentication establishes identity.",
            "Authorization determines permissions.",
        )

        segments = reconstruct_page_segments(pages)

        self.assertEqual(len(segments), 2)
        self.assertEqual(self.cross_page_segments(segments), [])

    def test_heading_boundary(self):

        pages = self.make_pages(
            "Service models",
            "Infrastructure as a Service provides resources.",
        )

        segments = reconstruct_page_segments(pages)

        self.assertEqual(self.cross_page_segments(segments), [])

    def test_short_heading_lowercase_start(self):

        pages = self.make_pages(
            "Service models",
            "infrastructure provides resources.",
        )

        segments = reconstruct_page_segments(pages)

        self.assertEqual(self.cross_page_segments(segments), [])

    def test_numbered_heading(self):

        pages = self.make_pages(
            "The previous section is complete.",
            "1. Password Management and Account Recovery",
        )

        segments = reconstruct_page_segments(pages)

        self.assertEqual(self.cross_page_segments(segments), [])

    def test_uppercase_start_rejected(self):

        self.assertFalse(
            is_plausible_continuation(
                "Authorization determines what",
                "Encryption protects data.",
            )
        )

    def test_incomplete_following_fragment(self):

        self.assertFalse(
            is_plausible_continuation(
                "Authorization determines what",
                "an authenticated identity",
            )
        )

    def test_colon_boundary(self):

        self.assertFalse(
            is_plausible_continuation(
                "The following services include:",
                "database management.",
            )
        )

    def test_list_boundary(self):

        self.assertFalse(
            is_plausible_continuation(
                "1. Database management services",
                "provide access to data.",
            )
        )

    def test_nonconsecutive_pages(self):

        pages = self.make_pages(
            "Authorization determines what",
            "an authenticated identity is allowed to do.",
            1,
            3,
        )

        segments = reconstruct_page_segments(pages)

        self.assertEqual(self.cross_page_segments(segments), [])

    def test_empty_intervening_page(self):

        pages = [
            {
                "page_number": 1,
                "text": "Authorization determines what",
            },
            {
                "page_number": 2,
                "text": "",
            },
            {
                "page_number": 3,
                "text": "an authenticated identity can do.",
            },
        ]

        segments = reconstruct_page_segments(pages)

        self.assertEqual(self.cross_page_segments(segments), [])

    def test_surrounding_content_preserved(self):

        pages = self.make_pages(
            "Authentication establishes identity. "
            "Authorization determines what",
            "an authenticated identity is allowed to do. "
            "Encryption protects information.",
        )

        segments = reconstruct_page_segments(pages)

        self.assertEqual(
            segments,
            [
                {
                    "page_number": 1,
                    "page_end": 1,
                    "content": (
                        "Authentication establishes identity."
                    ),
                },
                {
                    "page_number": 1,
                    "page_end": 2,
                    "content": (
                        "Authorization determines what "
                        "an authenticated identity is allowed to do."
                    ),
                },
                {
                    "page_number": 2,
                    "page_end": 2,
                    "content": "Encryption protects information.",
                },
            ],
        )

    def test_multiple_cross_page_boundaries(self):

        pages = [
            {
                "page_number": 4,
                "text": "Authorization determines what",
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
                "text": "parameters.",
            },
        ]

        segments = reconstruct_page_segments(pages)

        self.assertEqual(len(segments), 2)

        self.assertEqual(
            [
                (segment["page_number"], segment["page_end"])
                for segment in segments
            ],
            [(4, 5), (5, 6)],
        )

    def test_input_immutability(self):

        pages = self.make_pages(
            "Authorization determines what",
            "an authenticated identity can do.",
        )

        original = deepcopy(pages)

        reconstruct_page_segments(pages)

        self.assertEqual(pages, original)

    def test_content_preservation(self):

        pages = self.make_pages(
            "Authentication establishes identity. "
            "Authorization determines what",
            "an authenticated identity can do. "
            "Backups protect data.",
        )

        segments = reconstruct_page_segments(pages)

        original_words = " ".join(
            page["text"] for page in pages
        ).split()

        reconstructed_words = " ".join(
            segment["content"] for segment in segments
        ).split()

        self.assertEqual(
            original_words,
            reconstructed_words,
        )

    def test_single_page(self):

        self.assertEqual(
            reconstruct_page_segments([
                {
                    "page_number": 1,
                    "text": "Database security.",
                }
            ]),
            [{
                "page_number": 1,
                "page_end": 1,
                "content": "Database security.",
            }],
        )

    def test_empty_input(self):

        self.assertEqual(
            reconstruct_page_segments([]),
            [],
        )

    def test_duplicate_page_numbers(self):

        with self.assertRaises(ValueError):

            reconstruct_page_segments(
                self.make_pages(
                    "First content.",
                    "Second content.",
                    1,
                    1,
                )
            )

    def test_out_of_order_pages(self):

        with self.assertRaises(ValueError):

            reconstruct_page_segments(
                self.make_pages(
                    "First content.",
                    "Second content.",
                    2,
                    1,
                )
            )

    def test_terminal_punctuation(self):

        self.assertTrue(
            ends_with_sentence_punctuation("Database ready.")
        )

        self.assertTrue(
            ends_with_sentence_punctuation('Reported "Success."')
        )

        self.assertFalse(
            ends_with_sentence_punctuation(
                "Authorization determines what"
            )
        )

    def test_deterministic_reconstruction(self):

        pages = self.make_pages(
            "Authorization determines what",
            "an authenticated identity can do.",
        )

        self.assertEqual(
            reconstruct_page_segments(pages),
            reconstruct_page_segments(pages),
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)
