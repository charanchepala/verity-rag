
import unittest

from app.ingestion.sentence_splitter import (
    split_into_sentences,
    is_abbreviation,
)


class TestSentenceSplitter(unittest.TestCase):

    def test_single_sentence(self):

        text = "PostgreSQL supports transactions."

        self.assertEqual(
            split_into_sentences(text),
            [text],
        )

    def test_multiple_sentences(self):

        text = (
            "Authentication establishes identity. "
            "Authorization determines permissions."
        )

        self.assertEqual(
            split_into_sentences(text),
            [
                "Authentication establishes identity.",
                "Authorization determines permissions.",
            ],
        )

    def test_question_and_exclamation(self):

        self.assertEqual(
            split_into_sentences(
                "Is the database available? Yes! Continue."
            ),
            [
                "Is the database available?",
                "Yes!",
                "Continue.",
            ],
        )

    def test_decimal_numbers(self):

        self.assertEqual(
            split_into_sentences(
                "The version is 3.14. Installation succeeded."
            ),
            [
                "The version is 3.14.",
                "Installation succeeded.",
            ],
        )

    def test_version_numbers(self):

        self.assertEqual(
            split_into_sentences(
                "Python 3.12.1 is installed. Continue."
            ),
            [
                "Python 3.12.1 is installed.",
                "Continue.",
            ],
        )

    def test_common_abbreviation(self):

        self.assertEqual(
            split_into_sentences(
                "Dr. Smith manages the database. "
                "The database is secure."
            ),
            [
                "Dr. Smith manages the database.",
                "The database is secure.",
            ],
        )

    def test_example_abbreviation(self):

        self.assertEqual(
            split_into_sentences(
                "Use strong credentials, e.g. unique passwords. "
                "Enable multifactor authentication."
            ),
            [
                "Use strong credentials, e.g. unique passwords.",
                "Enable multifactor authentication.",
            ],
        )

    def test_explanation_abbreviation(self):

        self.assertEqual(
            split_into_sentences(
                "Use MFA, i.e. multifactor authentication. "
                "Protect user accounts."
            ),
            [
                "Use MFA, i.e. multifactor authentication.",
                "Protect user accounts.",
            ],
        )

    def test_dotted_initialism(self):

        self.assertEqual(
            split_into_sentences(
                "The U.S. organization stores data. "
                "Access is restricted."
            ),
            [
                "The U.S. organization stores data.",
                "Access is restricted.",
            ],
        )

    def test_person_initial(self):

        self.assertEqual(
            split_into_sentences(
                "A. Smith manages backups. "
                "Backups are encrypted."
            ),
            [
                "A. Smith manages backups.",
                "Backups are encrypted.",
            ],
        )

    def test_quoted_sentence(self):

        self.assertEqual(
            split_into_sentences(
                'The system reported "Success." '
                'The operation completed.'
            ),
            [
                'The system reported "Success."',
                'The operation completed.',
            ],
        )

    def test_parenthetical_sentence(self):

        self.assertEqual(
            split_into_sentences(
                "The operation completed (successfully.) "
                "The system restarted."
            ),
            [
                "The operation completed (successfully.)",
                "The system restarted.",
            ],
        )

    def test_incomplete_trailing_fragment(self):

        self.assertEqual(
            split_into_sentences(
                "Authentication establishes identity. "
                "Authorization determines what"
            ),
            [
                "Authentication establishes identity.",
                "Authorization determines what",
            ],
        )

    def test_only_incomplete_fragment(self):

        text = "Authorization determines what"

        self.assertEqual(
            split_into_sentences(text),
            [text],
        )

    def test_multiline_sentence(self):

        text = (
            "Authentication establishes\n"
            "the identity of a user. "
            "Authorization assigns permissions."
        )

        self.assertEqual(
            split_into_sentences(text),
            [
                "Authentication establishes\n"
                "the identity of a user.",
                "Authorization assigns permissions.",
            ],
        )

    def test_unicode_text(self):

        self.assertEqual(
            split_into_sentences(
                "Security protects data — including credentials. "
                "Access must be restricted."
            ),
            [
                "Security protects data — including credentials.",
                "Access must be restricted.",
            ],
        )

    def test_empty_text(self):

        self.assertEqual(
            split_into_sentences(""),
            [],
        )

    def test_whitespace_text(self):

        self.assertEqual(
            split_into_sentences(" \n\t "),
            [],
        )

    def test_content_preservation(self):

        text = (
            "Authentication establishes identity. "
            "Authorization determines permissions. "
            "PostgreSQL supports transactions."
        )

        sentences = split_into_sentences(text)

        self.assertEqual(
            " ".join(sentences).split(),
            text.split(),
        )

    def test_abbreviation_detection(self):

        self.assertTrue(is_abbreviation("Contact Dr."))
        self.assertTrue(is_abbreviation("Located in the U.S."))
        self.assertFalse(is_abbreviation("Database ready."))


if __name__ == "__main__":

    unittest.main(verbosity=2)
