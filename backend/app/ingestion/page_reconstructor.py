
import re

from app.ingestion.sentence_splitter import (
    split_into_sentences,
)


TERMINAL_PUNCTUATION = re.compile(
    r"""[.!?]["'”’)\]]*$"""
)

LIST_OR_HEADING_PATTERN = re.compile(
    r"^(?:[-*•]|\d+[.)]|[A-Za-z][.)])\s+"
)


def ends_with_sentence_punctuation(text: str) -> bool:
    """Check for terminal sentence punctuation."""

    return bool(
        TERMINAL_PUNCTUATION.search(text.strip())
    )


def is_plausible_continuation(
    previous_fragment: str,
    following_fragment: str,
) -> bool:
    """
    Conservatively identify possible cross-page
    sentence continuations.

    This is a structural heuristic, not a semantic
    guarantee.
    """

    previous_fragment = previous_fragment.strip()
    following_fragment = following_fragment.strip()

    if not previous_fragment or not following_fragment:
        return False

    if ends_with_sentence_punctuation(previous_fragment):
        return False

    if not ends_with_sentence_punctuation(following_fragment):
        return False

    if not following_fragment[0].islower():
        return False

    if LIST_OR_HEADING_PATTERN.match(previous_fragment):
        return False

    if LIST_OR_HEADING_PATTERN.match(following_fragment):
        return False

    # Reject short, heading-like previous fragments.

    if len(previous_fragment.split()) < 3:
        return False

    if previous_fragment.endswith((":", "-", "—")):
        return False

    return True


def extract_boundary_fragments(
    previous_text: str,
    following_text: str,
) -> tuple[str, str]:
    """
    Extract the trailing and leading sentence fragments.

    Restrict extraction to the final paragraph of the
    previous page and the first paragraph of the next.
    """

    previous_paragraphs = re.split(
        r"\n\s*\n",
        previous_text.strip(),
    )

    following_paragraphs = re.split(
        r"\n\s*\n",
        following_text.strip(),
    )

    previous_sentences = split_into_sentences(
        previous_paragraphs[-1]
    )

    following_sentences = split_into_sentences(
        following_paragraphs[0]
    )

    previous_fragment = (
        previous_sentences[-1]
        if previous_sentences
        else ""
    )

    following_fragment = (
        following_sentences[0]
        if following_sentences
        else ""
    )

    return previous_fragment, following_fragment


def reconstruct_page_segments(
    pages: list[dict],
) -> list[dict]:
    """
    Reconstruct plausible cross-page sentences while
    preserving page-range provenance.

    Does not mutate the supplied page records.
    """

    if not isinstance(pages, list):
        raise TypeError("pages must be a list.")

    working_pages = []
    previous_number = 0

    for page in pages:

        page_number = page["page_number"]
        text = page["text"]

        if type(page_number) is not int or page_number <= 0:
            raise ValueError("Invalid page number.")

        if page_number <= previous_number:
            raise ValueError(
                "Page numbers must be strictly increasing."
            )

        if not isinstance(text, str):
            raise TypeError("Page text must be a string.")

        working_pages.append({
            "page_number": page_number,
            "text": text.strip(),
        })

        previous_number = page_number

    segments = []

    for index, page in enumerate(working_pages):

        page_number = page["page_number"]
        current_text = page["text"]

        if not current_text:
            continue

        following = (
            working_pages[index + 1]
            if index + 1 < len(working_pages)
            else None
        )

        if (
            following is not None
            and following["page_number"] == page_number + 1
            and following["text"]
        ):

            following_text = following["text"]

            previous_fragment, following_fragment = (
                extract_boundary_fragments(
                    current_text,
                    following_text,
                )
            )

            if is_plausible_continuation(
                previous_fragment,
                following_fragment,
            ):

                # Confirm exact fragment positions before
                # removing or reconstructing any text.

                if (
                    current_text.endswith(previous_fragment)
                    and following_text.startswith(
                        following_fragment
                    )
                ):

                    remaining_current = current_text[
                        :-len(previous_fragment)
                    ].rstrip()

                    remaining_following = following_text[
                        len(following_fragment):
                    ].lstrip()

                    if remaining_current:

                        segments.append({
                            "page_number": page_number,
                            "page_end": page_number,
                            "content": remaining_current,
                        })

                    reconstructed = (
                        previous_fragment
                        + " "
                        + following_fragment
                    )

                    segments.append({
                        "page_number": page_number,
                        "page_end": following["page_number"],
                        "content": reconstructed,
                    })

                    following["text"] = remaining_following

                    continue

        segments.append({
            "page_number": page_number,
            "page_end": page_number,
            "content": current_text,
        })

    return segments
